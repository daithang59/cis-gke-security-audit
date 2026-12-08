from cis_gke_audit.models import Container, ProjectedToken, Resource, SecurityContext, Workload


def resource(kind, metadata):
    return Resource(kind, metadata.namespace or "", metadata.name, metadata.uid)


def owner(metadata):
    controller = next((ref for ref in metadata.owner_references or [] if ref.controller), None)
    return (controller.kind, controller.name) if controller else None


def workload(kind, item, pod_spec, pod_metadata):
    containers = tuple(
        Container(
            category,
            container.name,
            tuple(mount.name for mount in container.volume_mounts or ()),
            security_context(container.security_context),
        )
        for category, attribute in (
            ("regular", "containers"),
            ("init", "init_containers"),
            ("ephemeral", "ephemeral_containers"),
        )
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
        containers,
        tokens,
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
