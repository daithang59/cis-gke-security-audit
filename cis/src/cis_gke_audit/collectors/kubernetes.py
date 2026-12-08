import os
from pathlib import Path

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from cis_gke_audit.config import Target
from cis_gke_audit.models import Binding, CollectionError, Snapshot
from cis_gke_audit.normalizers.workloads import binds_default, owner, resource, workload

TIMEOUT = (5, 20)


def _pages(method, **kwargs):
    token = None
    while True:
        result = method(limit=250, _continue=token, _request_timeout=TIMEOUT, **kwargs)
        yield from result.items
        token = result.metadata._continue
        if not token:
            return


def _failure(operation, exc):
    if isinstance(exc, ApiException) and isinstance(exc.status, int) and exc.status > 0:
        return CollectionError(operation, f"HTTP {exc.status}")
    if isinstance(exc, ConfigException):
        return CollectionError(operation, "kubeconfig or credential plugin error")
    return CollectionError(operation, "connection or API response error")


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
            )
    except (ApiException, ConfigException, HTTPError, OSError, ValueError, KeyError) as exc:
        snapshot.errors.append(_failure("initialize Kubernetes API", exc))
        return snapshot


def collect_resources(namespace, core, apps, batch, rbac):
    snapshot = Snapshot()

    def fetch(operation, method, **kwargs):
        try:
            yield from _pages(method, **kwargs)
        except (ApiException, ConfigException, HTTPError, OSError, ValueError) as exc:
            snapshot.errors.append(_failure(operation, exc))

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
    if "default" not in snapshot.service_accounts and not any(
        error.operation == "list ServiceAccount" for error in snapshot.errors
    ):
        snapshot.errors.append(CollectionError("read default ServiceAccount", "missing resource"))

    for kind, bindings in (
        (
            "RoleBinding",
            fetch("list RoleBinding", rbac.list_namespaced_role_binding, namespace=namespace),
        ),
        ("ClusterRoleBinding", fetch("list ClusterRoleBinding", rbac.list_cluster_role_binding)),
    ):
        for binding in bindings:
            binding_namespace = binding.metadata.namespace
            if any(binds_default(s, binding_namespace, namespace) for s in binding.subjects or []):
                snapshot.bindings.append(
                    Binding(
                        resource(kind, binding.metadata),
                        binding.role_ref.kind,
                        binding.role_ref.name,
                    )
                )
    return snapshot
