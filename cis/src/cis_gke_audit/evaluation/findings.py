from dataclasses import asdict

from cis_gke_audit.evaluation.registry import RULES_BY_ID
from cis_gke_audit.models import Finding

WORKLOAD_OPERATIONS = {
    f"list {kind}"
    for kind in (
        "Deployment",
        "StatefulSet",
        "DaemonSet",
        "ReplicaSet",
        "ReplicationController",
        "Job",
        "CronJob",
        "Pod",
    )
}
ACCOUNT_OPERATIONS = WORKLOAD_OPERATIONS | {"list ServiceAccount", "read default ServiceAccount"}
RBAC_OPERATIONS = {"list Role", "list ClusterRole", "list RoleBinding", "list ClusterRoleBinding"}


def collection_errors(snapshot, operations, namespace, *, inventory=False, kubernetes=True):
    return [
        asdict(error)
        for error in snapshot.errors
        if (
            (not error.namespace or error.namespace == namespace)
            and error.operation in operations
            or kubernetes
            and error.operation in {"select kubeconfig context", "initialize Kubernetes API"}
            or inventory
            and error.operation.startswith("inventory ")
            and error.namespace in {namespace, "default"}
        )
    ]


def finding(
    cis_id,
    namespace,
    timestamp,
    errors,
    violations,
    reviews,
    evidence,
    pass_reason,
    *,
    not_applicable=None,
    resource=None,
):
    rule = RULES_BY_ID[cis_id]
    if errors:
        status, reason = "ERROR", "Required audit evidence could not be collected."
    elif violations:
        status, reason = "FAIL", "One or more in-scope resources violate the check."
    elif reviews:
        status, reason = "REVIEW", "Evidence or a reviewer confirmation is still required."
    elif not_applicable:
        status, reason = "N/A", not_applicable
    else:
        status, reason = "PASS", pass_reason
    return Finding(
        rule.cis_id,
        rule.title,
        rule.level,
        rule.assessment_type,
        resource or {"kind": "Namespace", "name": namespace},
        status,
        {
            **evidence,
            "violations": violations,
            "review_items": reviews,
            "collection_errors": errors,
        },
        reason,
        timestamp.isoformat(),
    )
