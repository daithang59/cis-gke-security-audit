from dataclasses import asdict

from cis_gke_audit.evaluation.findings import (
    RBAC_OPERATIONS,
    WORKLOAD_OPERATIONS,
    collection_errors,
    finding,
)

READ_VERBS = {"get", "list", "watch"}


def _secret_read(permission):
    return (
        bool({"", "*"}.intersection(permission.api_groups))
        and bool({"secrets", "*"}.intersection(permission.resources))
        and bool((READ_VERBS | {"*"}).intersection(permission.verbs))
    )


def _service_account(subject):
    if subject.kind == "ServiceAccount":
        return subject.namespace, subject.name
    if subject.kind == "User" and subject.name.startswith("system:serviceaccount:"):
        parts = subject.name.split(":")
        if len(parts) == 4:
            return parts[2], parts[3]
    return None


def _approved(grant, binding, subject, permission):
    resource = binding.resource
    return (
        (grant.binding_kind, grant.binding_namespace, grant.binding_name)
        == (resource.kind, resource.namespace, resource.name)
        and (grant.role_kind, grant.role_name) == (binding.role_kind, binding.role_name)
        and (grant.subject_kind, grant.subject_namespace, grant.subject_name)
        == (subject.kind, subject.namespace, subject.name)
        and all(
            set(getattr(grant, field)) == set(getattr(permission, field))
            for field in ("api_groups", "resources", "verbs", "resource_names")
        )
    )


def evaluate(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    context = policy.controls_context.secret_access
    workload_accounts = {
        (namespace, item.service_account or "default")
        for item in snapshot.workloads
        if item.resource.namespace == namespace
    }
    grants, violations, reviews = [], [], []
    for binding in sorted(
        snapshot.rbac_bindings, key=lambda entry: (entry.resource.kind, entry.resource.name)
    ):
        scope = binding.resource.namespace
        if scope not in {"", namespace}:
            continue
        role_scope = scope if binding.role_kind == "Role" else ""
        rules = snapshot.roles.get((binding.role_kind, role_scope, binding.role_name))
        if not binding.subjects:
            continue
        if rules is None:
            reviews.append(f"{binding.resource.name}: roleRef could not be resolved.")
            continue
        for permission in filter(_secret_read, rules):
            for subject in binding.subjects:
                account = _service_account(subject)
                default_access = account == (namespace, "default") or (
                    subject.kind == "Group"
                    and subject.name
                    in {
                        "system:authenticated",
                        "system:serviceaccounts",
                        f"system:serviceaccounts:{namespace}",
                    }
                )
                wildcard = any(
                    "*" in values
                    for values in (permission.api_groups, permission.resources, permission.verbs)
                )
                approval = next(
                    (
                        grant
                        for grant in context.approved_grants
                        if _approved(grant, binding, subject, permission)
                    ),
                    None,
                )
                label = f"{binding.resource.kind}/{binding.resource.name} → {subject.name}"
                if default_access:
                    violations.append(f"{label}: grants Secret reads to the target default SA.")
                elif account in workload_accounts and wildcard:
                    violations.append(f"{label}: grants wildcard Secret access to a workload SA.")
                elif approval is None:
                    reviews.append(f"{label}: verify the need for this exact Secret read grant.")
                grants.append(
                    {
                        "binding": asdict(binding.resource),
                        "role_kind": binding.role_kind,
                        "role_name": binding.role_name,
                        "subject": asdict(subject),
                        "access_namespace": scope or None,
                        "permission": asdict(permission),
                        "approval": approval.model_dump() if approval else None,
                    }
                )
    if any(grant["subject"]["kind"] == "Group" for grant in grants) and not context.identity_review:
        reviews.append("Confirm membership and need for in-scope groups with Secret access.")
    return finding(
        "4.1.2",
        namespace,
        timestamp,
        collection_errors(snapshot, WORKLOAD_OPERATIONS | RBAC_OPERATIONS, namespace),
        violations,
        reviews,
        {
            "grants": grants,
            "identity_review": context.identity_review.model_dump()
            if context.identity_review
            else None,
        },
        "Every observed in-scope Kubernetes RBAC Secret read grant is covered by the policy.",
    )
