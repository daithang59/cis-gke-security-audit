from cis_gke_audit.models import Resource, Workload


def resource(kind, metadata):
    return Resource(kind, metadata.namespace or "", metadata.name, metadata.uid)


def owner(metadata):
    controller = next((ref for ref in metadata.owner_references or [] if ref.controller), None)
    return (controller.kind, controller.name) if controller else None


def workload(kind, item, pod_spec, pod_metadata):
    return Workload(
        resource(kind, item.metadata),
        pod_spec.service_account_name,
        pod_spec.automount_service_account_token,
        owner(item.metadata),
        (pod_metadata.labels or {}).get("cnpg.io/cluster") if pod_metadata else None,
    )


def binds_default(subject, binding_namespace, namespace):
    if subject.kind == "ServiceAccount":
        return subject.name == "default" and (subject.namespace or binding_namespace) == namespace
    return subject.kind == "User" and subject.name == f"system:serviceaccount:{namespace}:default"
