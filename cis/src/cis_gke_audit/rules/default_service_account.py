from dataclasses import asdict
from datetime import datetime

from cis_gke_audit.config import Policy
from cis_gke_audit.evaluation.findings import ACCOUNT_OPERATIONS, collection_errors
from cis_gke_audit.evaluation.registry import DEFAULT_SERVICE_ACCOUNT
from cis_gke_audit.models import Finding, Snapshot, Status
from cis_gke_audit.normalizers.workloads import effective_automount, token_policy, workload_index


def evaluate(snapshot: Snapshot, policy: Policy, timestamp: datetime) -> Finding:
    annotations = policy.controls_context.default_account
    exceptions = {
        (entry.kind, entry.namespace, entry.name): entry
        for entry in annotations.approved_default_bindings
    }
    namespace = policy.environment.app_namespace
    by_name = workload_index(
        item for item in snapshot.workloads if item.resource.namespace == namespace
    )
    errors = collection_errors(
        snapshot, ACCOUNT_OPERATIONS | {"list RoleBinding", "list ClusterRoleBinding"}, namespace
    )
    violations = []
    reviews = []
    workload_evidence = []
    binding_evidence = []

    for _, item in sorted(by_name.items()):
        account = item.service_account or "default"
        _, requires_token = token_policy(item, by_name, policy)
        effective = effective_automount(item, snapshot.service_accounts)

        issues = []
        if account == "default":
            issues.append("uses_default_service_account")
        if requires_token is False and item.automount is not False:
            issues.append("pod_spec_does_not_disable_token_automount")
        needs_review = requires_token is None and item.automount is not False
        workload_evidence.append(
            {
                "resource": asdict(item.resource),
                "declared_service_account": item.service_account,
                "effective_service_account": account,
                "pod_automount": item.automount,
                "effective_automount": effective,
                "requires_k8s_api_token": requires_token,
                "issues": issues,
                "needs_token_review": needs_review,
            }
        )
        resource_label = f"{item.resource.kind}/{item.resource.name}"
        violations.extend(f"{resource_label}: {issue}" for issue in issues)
        if needs_review:
            reviews.append(f"{resource_label}: Kubernetes API token need is unconfirmed.")

    for binding in sorted(snapshot.bindings, key=lambda b: (b.resource.kind, b.resource.name)):
        binding_id = (binding.resource.kind, binding.resource.namespace, binding.resource.name)
        exception = exceptions.get(binding_id)
        binding_evidence.append(
            {
                **asdict(binding),
                "exception": exception.model_dump() if exception else None,
            }
        )
        if exception is None:
            violations.append(f"{binding.resource.kind}/{binding.resource.name}: binds default.")

    default_automount = snapshot.service_accounts.get("default")
    if (
        annotations.default_token_disable_required
        and "default" in snapshot.service_accounts
        and default_automount is not False
    ):
        violations.append("ServiceAccount/default: policy requires disabling token automount.")
    if not workload_evidence:
        reviews.append("No workload was found in the audit namespace.")

    status: Status
    if errors:
        status = "ERROR"
        reason = "Required Kubernetes evidence could not be collected."
    elif violations:
        status = "FAIL"
        reason = "One or more workloads or bindings violate the default service account policy."
    elif reviews:
        status = "REVIEW"
        reason = "Workload presence or Kubernetes API token requirements need confirmation."
    else:
        status = "PASS"
        reason = "Workloads and direct bindings meet the checks in the selected namespace."

    rule = DEFAULT_SERVICE_ACCOUNT
    return Finding(
        cis_id=rule.cis_id,
        title=rule.title,
        level=rule.level,
        assessment_type=rule.assessment_type,
        resource={"kind": "Namespace", "name": policy.environment.app_namespace},
        status=status,
        evidence={
            "default_service_account": {
                "observed": "default" in snapshot.service_accounts,
                "automount": default_automount,
                "disable_required": annotations.default_token_disable_required,
            },
            "workloads": workload_evidence,
            "bindings": binding_evidence,
            "violations": violations,
            "review_items": reviews,
            "collection_errors": errors,
        },
        reason=reason,
        timestamp=timestamp.isoformat(),
    )
