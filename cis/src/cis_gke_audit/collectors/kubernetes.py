import os
from pathlib import Path

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from cis_gke_audit.collectors.inventory import INVENTORY_RESOURCES, metadata_items
from cis_gke_audit.collectors.workload_dependencies import collect_dependencies
from cis_gke_audit.config import Target
from cis_gke_audit.models import Binding, CollectionError, Permission, Snapshot, Subject
from cis_gke_audit.normalizers.workloads import binds_default, owner, resource, workload

TIMEOUT = (5, 20)
API_ERRORS = (ApiException, ConfigException, HTTPError, OSError, ValueError, KeyError)


def _pages(method, **kwargs):
    token = None
    while True:
        result = method(limit=250, _continue=token, _request_timeout=TIMEOUT, **kwargs)
        yield from result.items
        token = result.metadata._continue
        if not token:
            return


def _failure(operation, exc, namespace=""):
    if isinstance(exc, ApiException) and isinstance(exc.status, int) and exc.status > 0:
        return CollectionError(operation, f"HTTP {exc.status}", namespace)
    if isinstance(exc, ConfigException):
        return CollectionError(operation, "kubeconfig or credential plugin error", namespace)
    return CollectionError(operation, "connection or API response error", namespace)


def collect(target: Target, kubeconfig: Path | None, context: str | None) -> Snapshot:
    snapshot = Snapshot()
    path = (
        str(kubeconfig)
        if kubeconfig
        else (os.environ.get("KUBECONFIG") or str(Path.home() / ".kube" / "config"))
    )
    name = context or target.kube_name
    try:
        contexts, _ = config.list_kube_config_contexts(config_file=path)
        selected = next((entry for entry in contexts if entry["name"] == name), None)
        if not selected or selected["context"].get("cluster") != target.kube_name:
            snapshot.errors.append(
                CollectionError("select kubeconfig context", "GKE target mismatch")
            )
            return snapshot
        configuration = client.Configuration()
        config.load_kube_config(
            config_file=path,
            context=name,
            client_configuration=configuration,
            persist_config=False,
        )
        with client.ApiClient(configuration) as api:
            return collect_resources(
                target.namespace,
                client.CoreV1Api(api),
                client.AppsV1Api(api),
                client.BatchV1Api(api),
                client.RbacAuthorizationV1Api(api),
                api,
                phase3=True,
            )
    except API_ERRORS as exc:
        snapshot.errors.append(_failure("initialize Kubernetes API", exc))
        return snapshot


def collect_resources(namespace, core, apps, batch, rbac, api, *, phase3=False):
    snapshot = Snapshot()

    def fetch(operation, method, **kwargs):
        try:
            yield from _pages(method, **kwargs)
        except API_ERRORS as exc:
            snapshot.errors.append(_failure(operation, exc, kwargs.get("namespace", "")))

    calls = (
        ("Deployment", apps.list_namespaced_deployment),
        ("StatefulSet", apps.list_namespaced_stateful_set),
        ("DaemonSet", apps.list_namespaced_daemon_set),
        ("ReplicaSet", apps.list_namespaced_replica_set),
        ("ReplicationController", core.list_namespaced_replication_controller),
        ("Job", batch.list_namespaced_job),
        ("CronJob", batch.list_namespaced_cron_job),
        ("Pod", core.list_namespaced_pod),
    )
    for kind, method in calls:
        for item in fetch(f"list {kind}", method, namespace=namespace):
            if kind == "Pod":
                if item.status and item.status.phase in {"Succeeded", "Failed"}:
                    continue
                snapshot.workloads.append(workload(kind, item, item.spec, item.metadata))
                continue
            if kind == "ReplicaSet" and (owner(item.metadata) or ("", ""))[0] == "Deployment":
                if not item.spec.replicas:
                    continue
            template = (
                item.spec.job_template.spec.template if kind == "CronJob" else item.spec.template
            )
            if template and template.spec:
                snapshot.workloads.append(workload(kind, item, template.spec, template.metadata))

    for account in fetch(
        "list ServiceAccount", core.list_namespaced_service_account, namespace=namespace
    ):
        snapshot.service_accounts[account.metadata.name] = account.automount_service_account_token
        identity = (getattr(account.metadata, "annotations", None) or {}).get(
            "iam.gke.io/gcp-service-account"
        )
        if identity:
            snapshot.account_identities[account.metadata.name] = identity
    if "default" not in snapshot.service_accounts and not any(
        error.operation == "list ServiceAccount" for error in snapshot.errors
    ):
        snapshot.errors.append(
            CollectionError("read default ServiceAccount", "missing resource", namespace)
        )

    try:
        selected = core.read_namespace(namespace, _request_timeout=TIMEOUT)
        snapshot.namespace_labels = {
            key: value
            for key, value in (selected.metadata.labels or {}).items()
            if key.startswith("pod-security.kubernetes.io/")
        }
    except API_ERRORS as exc:
        snapshot.errors.append(_failure("read Namespace", exc, namespace))

    for kind, roles in (
        ("Role", fetch("list Role", rbac.list_namespaced_role, namespace=namespace)),
        ("ClusterRole", fetch("list ClusterRole", rbac.list_cluster_role)),
    ):
        for role in roles:
            snapshot.roles[kind, role.metadata.namespace or "", role.metadata.name] = tuple(
                Permission(
                    tuple(sorted(set(rule.api_groups or ()))),
                    tuple(sorted(set(rule.resources or ()))),
                    tuple(sorted(set(rule.verbs or ()))),
                    tuple(sorted(set(rule.resource_names or ()))),
                )
                for rule in role.rules or ()
            )

    for kind, bindings in (
        (
            "RoleBinding",
            fetch("list RoleBinding", rbac.list_namespaced_role_binding, namespace=namespace),
        ),
        ("ClusterRoleBinding", fetch("list ClusterRoleBinding", rbac.list_cluster_role_binding)),
    ):
        for binding in bindings:
            binding_namespace = binding.metadata.namespace
            subjects = binding.subjects or ()
            reference = resource(kind, binding.metadata)
            role_kind, role_name = binding.role_ref.kind, binding.role_ref.name
            snapshot.rbac_bindings.append(
                Binding(
                    reference,
                    role_kind,
                    role_name,
                    tuple(
                        Subject(
                            subject.kind,
                            subject.name,
                            (subject.namespace or binding_namespace or "")
                            if subject.kind == "ServiceAccount"
                            else "",
                        )
                        for subject in subjects
                    ),
                )
            )
            if any(binds_default(subject, binding_namespace, namespace) for subject in subjects):
                snapshot.bindings.append(Binding(reference, role_kind, role_name))

    for scope in dict.fromkeys((namespace, "default")):
        for kind, base, plural in INVENTORY_RESOURCES:
            try:
                snapshot.inventory.extend(metadata_items(api, scope, kind, base, plural, TIMEOUT))
            except API_ERRORS as exc:
                snapshot.errors.append(_failure(f"inventory {kind}", exc, scope))
    if phase3:
        collect_dependencies(
            snapshot,
            namespace,
            core,
            client.NetworkingV1Api(api),
            client.StorageV1Api(api),
            client.CustomObjectsApi(api),
            api.sanitize_for_serialization,
            fetch,
            API_ERRORS,
            _failure,
            TIMEOUT,
        )
    return snapshot
