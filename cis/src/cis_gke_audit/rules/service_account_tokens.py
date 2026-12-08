from dataclasses import asdict

from cis_gke_audit.evaluation.findings import ACCOUNT_OPERATIONS, collection_errors, finding
from cis_gke_audit.normalizers.workloads import effective_automount, token_policy, workload_index


def evaluate(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    by_name = workload_index(
        item for item in snapshot.workloads if item.resource.namespace == namespace
    )
    context = policy.controls_context.token
    evidence, violations, reviews = [], [], []
    for key, item in sorted(by_name.items()):
        policy_key, required = token_policy(item, by_name, policy)
        account = item.service_account or "default"
        effective = effective_automount(item, snapshot.service_accounts)
        approval = next(
            (
                entry
                for entry in context.approved_api_access
                if (entry.namespace, entry.kind, entry.name) == policy_key
                and entry.service_account == account
            ),
            None,
        )
        projections = []
        default_projection = False
        unresolved_audiences = set()
        for token in item.tokens:
            mounts = [
                f"{container.category}/{container.name}"
                for container in item.containers
                if token.volume in container.mounts
            ]
            projections.append({**asdict(token), "mounted_by": mounts})
            if mounts:
                if not token.audience:
                    default_projection = True
                elif (
                    not approval or token.audience not in approval.audiences or required is not True
                ):
                    unresolved_audiences.add(token.audience)
        label = f"{key[1]}/{key[2]}"
        if account not in snapshot.service_accounts:
            reviews.append(f"{label}: referenced ServiceAccount could not be confirmed.")
        if effective is None:
            reviews.append(f"{label}: effective automount cannot be determined.")
        if required is False and (effective is True or default_projection):
            violations.append(
                f"{label}: Kubernetes API token configured without a documented need."
            )
        if required is None and (effective is True or default_projection):
            reviews.append(f"{label}: confirm whether Kubernetes API access is required.")
        if required is True:
            if account == "default":
                violations.append(f"{label}: API access should use a dedicated ServiceAccount.")
            if approval is None:
                reviews.append(f"{label}: confirm dedicated account and least privilege RBAC.")
            if effective is False and not any(p["mounted_by"] for p in projections):
                reviews.append(
                    f"{label}: confirm the authentication mechanism used for API access."
                )
        if unresolved_audiences:
            reviews.append(f"{label}: confirm the purpose of custom token audiences.")
        evidence.append(
            {
                "resource": asdict(item.resource),
                "service_account": account,
                "pod_automount": item.automount,
                "service_account_automount": snapshot.service_accounts.get(account),
                "effective_automount": effective,
                "requires_k8s_api_token": required,
                "projected_tokens": projections,
                "unconfirmed_audiences": sorted(unresolved_audiences),
                "approval": approval.model_dump() if approval else None,
            }
        )
    if not evidence:
        reviews.append("No in-scope workload was found.")
    return finding(
        "4.1.5",
        namespace,
        timestamp,
        collection_errors(snapshot, ACCOUNT_OPERATIONS, namespace),
        violations,
        reviews,
        {"workloads": evidence},
        "Observed token configuration aligns with confirmed Kubernetes API access needs.",
    )
