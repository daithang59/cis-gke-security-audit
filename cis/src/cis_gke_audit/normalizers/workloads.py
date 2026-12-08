import re

from cis_gke_audit.models import Container, ProjectedToken, Resource, SecurityContext, Workload

SENSITIVE_ENV = {"DATABASE_URL", "JWT_ACCESS_SECRET", "JWT_REFRESH_SECRET", "POSTGRES_PASSWORD"}


def resource(kind, metadata):
    return Resource(kind, metadata.namespace or "", metadata.name, metadata.uid)


def owner(metadata):
    controller = next((ref for ref in metadata.owner_references or [] if ref.controller), None)
    return (controller.kind, controller.name) if controller else None


def workload(kind, item, pod_spec, pod_metadata):
    status = getattr(item, "status", None) if kind == "Pod" else None
    containers = []
    for category, attribute, status_field in (
        ("regular", "containers", "container_statuses"),
        ("init", "init_containers", "init_container_statuses"),
        ("ephemeral", "ephemeral_containers", "ephemeral_container_statuses"),
    ):
        image_ids = {
            entry.name: entry.image_id for entry in getattr(status, status_field, None) or ()
        }
        containers.extend(
            normalize_container(category, container, image_ids.get(container.name))
            for container in getattr(pod_spec, attribute, None) or ()
        )
    tokens = tuple(
        ProjectedToken(volume.name, source.service_account_token.audience)
        for volume in getattr(pod_spec, "volumes", None) or ()
        if volume.projected
        for source in volume.projected.sources or ()
        if source.service_account_token
    )
    return Workload(
        resource(kind, item.metadata),
        pod_spec.service_account_name,
        pod_spec.automount_service_account_token,
        owner(item.metadata),
        (pod_metadata.labels or {}).get("cnpg.io/cluster") if pod_metadata else None,
        security_context(getattr(pod_spec, "security_context", None)),
        tuple(containers),
        tokens,
        {
            volume.name: names
            for volume in getattr(pod_spec, "volumes", None) or ()
            if (names := secret_volume_names(volume))
        },
        tuple(
            claim.claim_name
            for volume in getattr(pod_spec, "volumes", None) or ()
            if (claim := getattr(volume, "persistent_volume_claim", None))
        ),
    )


def normalize_container(category, container, image_id):
    refs = []
    literals = []
    for env in getattr(container, "env", None) or ():
        ref = getattr(env.value_from, "secret_key_ref", None)
        if ref:
            refs.append(("secretKeyRef", env.name, ref.name))
        elif (
            env.name in SENSITIVE_ENV
            and env.value
            and not re.fullmatch(r"\$\([\w.-]+\)", env.value)
        ):
            literals.append(env.name)
    refs.extend(
        ("secretRef", source.prefix or "", source.secret_ref.name)
        for source in getattr(container, "env_from", None) or ()
        if source.secret_ref
    )
    return Container(
        category,
        container.name,
        tuple(mount.name for mount in container.volume_mounts or ()),
        security_context(container.security_context),
        getattr(container, "image", None),
        image_id,
        tuple(refs),
        tuple(literals),
    )


def secret_volume_names(volume):
    direct = getattr(volume, "secret", None)
    projected = getattr(volume, "projected", None)
    if direct:
        return (direct.secret_name,)
    return tuple(
        source.secret.name for source in getattr(projected, "sources", None) or () if source.secret
    )


def security_context(context):
    fields = ("run_as_non_root", "run_as_user", "privileged", "allow_privilege_escalation")
    non_root, uid, privileged, allow_escalation = (
        getattr(context, field, None) for field in fields
    )
    seccomp = getattr(context, "seccomp_profile", None)
    capabilities = getattr(context, "capabilities", None)
    return SecurityContext(
        non_root,
        uid,
        getattr(seccomp, "type", None),
        getattr(seccomp, "localhost_profile", None),
        privileged,
        allow_escalation,
        tuple(sorted(getattr(capabilities, "add", None) or ())),
        tuple(sorted(getattr(capabilities, "drop", None) or ())),
    )


def workload_index(items):
    return {
        (item.resource.namespace, item.resource.kind, item.resource.name): item for item in items
    }


def token_policy(item, by_name, policy):
    database = policy.workloads.database
    namespace = item.resource.namespace
    if database and namespace == database.namespace and item.cnpg_cluster == database.cluster_name:
        return (namespace, "Cluster", database.cluster_name), database.requires_k8s_api_token

    configured = {
        (entry.namespace, entry.kind, entry.name): entry.requires_k8s_api_token
        for entry in policy.workloads.application
    }
    key = (namespace, item.resource.kind, item.resource.name)
    root = key
    visited = set()
    while key and key not in visited:
        root = key
        if key in configured:
            return key, configured[key]
        visited.add(key)
        candidate = by_name.get(key)
        key = (namespace, *candidate.owner) if candidate and candidate.owner else None
    return root, None


def effective_automount(item, accounts):
    if item.automount is not None:
        return item.automount
    account = item.service_account or "default"
    if account in accounts:
        return accounts[account] is not False
    return None


def binds_default(subject, binding_namespace, namespace):
    if subject.kind == "ServiceAccount":
        return subject.name == "default" and (subject.namespace or binding_namespace) == namespace
    return subject.kind == "User" and subject.name == f"system:serviceaccount:{namespace}:default"
