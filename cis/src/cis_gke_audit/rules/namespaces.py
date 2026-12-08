from dataclasses import asdict

from cis_gke_audit.evaluation.findings import collection_errors, finding

PSS_LABEL = "pod-security.kubernetes.io/enforce"
DEFAULT_OBJECTS = {
    ("Service", "kubernetes"),
    ("ServiceAccount", "default"),
    ("ConfigMap", "kube-root-ca.crt"),
}


def evaluate_pod_security(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    context = policy.controls_context.pod_security
    observed = snapshot.namespace_labels.get(PSS_LABEL)
    version = snapshot.namespace_labels.get(f"{PSS_LABEL}-version", "latest")
    errors = collection_errors(snapshot, {"read Namespace"}, namespace)
    satisfies_cis = observed in {"baseline", "restricted"}
    violations = [] if satisfies_cis else ["Namespace must enforce baseline or restricted."]

    if errors:
        lab = {"status": "ERROR", "reason": "Namespace labels could not be verified."}
    elif not satisfies_cis or (
        context.minimum_enforce_level == "restricted" and observed != "restricted"
    ):
        lab = {"status": "FAIL", "reason": "Namespace enforcement is below the lab requirement."}
    elif not context.require_dry_run_evidence:
        lab = {"status": "N/A", "reason": "Policy does not require a dry-run confirmation."}
    else:
        approval = context.dry_run
        if approval and (
            approval.namespace == namespace
            and approval.profile == observed
            and approval.enforce_version == version
            and approval.manifest_revision == policy.source_control.manifest_revision
        ):
            lab = {
                "status": approval.result,
                "reason": "Reviewer provided server-side dry-run evidence.",
                "approval": approval.model_dump(),
            }
        else:
            lab = {
                "status": "REVIEW",
                "reason": "Dry-run confirmation is missing or does not match.",
            }

    return finding(
        "4.2.1",
        namespace,
        timestamp,
        errors,
        violations,
        [],
        {
            "labels": snapshot.namespace_labels,
            "cis_enforcement": {
                "status": "ERROR" if errors else "PASS" if satisfies_cis else "FAIL",
                "observed": observed,
            },
            "lab_dry_run": lab,
        },
        "Namespace enforces a CIS-compliant Pod Security Standards profile.",
    )


def _vleague_inventory(items, policy):
    expected = {(workload.kind, workload.name) for workload in policy.workloads.application}
    database = policy.workloads.database
    if database:
        expected.add(("Cluster", database.cluster_name))
    known = {
        item.resource
        for item in items
        if item.part_of == "vleague"
        or (item.resource.kind, item.resource.name) in expected
        or (database and item.cnpg_cluster == database.cluster_name)
    }
    # Index by namespace as owner relationships between namespaced objects are local.
    known_owners = {(resource.namespace, resource.uid) for resource in known if resource.uid}
    while True:
        children = {
            item.resource
            for item in items
            if (item.resource.namespace, item.owner_uid) in known_owners
        } - known
        if not children:
            return known
        known.update(children)
        known_owners.update((obj.namespace, obj.uid) for obj in children if obj.uid)


def evaluate_placement(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    context = policy.controls_context.namespace
    scope = {namespace, "default"}
    items = sorted(
        (item for item in snapshot.inventory if item.resource.namespace in scope),
        key=lambda item: (item.resource.namespace, item.resource.kind, item.resource.name),
    )
    known = _vleague_inventory(items, policy)
    violations, reviews, inventory = [], [], []
    for item in items:
        resource = item.resource
        if resource in known:
            ownership = "VLeague"
            if resource.namespace == "default":
                violations.append(f"default/{resource.kind}/{resource.name}: VLeague resource.")
        elif resource.namespace == "default":
            if (resource.kind, resource.name) in DEFAULT_OBJECTS:
                continue
            ownership = "unconfirmed"
            reviews.append(f"default/{resource.kind}/{resource.name}: confirm workload ownership.")
        else:
            ownership = "target namespace"
        inventory.append({"resource": asdict(resource), "ownership": ownership})
    if not known:
        reviews.append("No VLeague resource could be identified in the inspected namespaces.")
    if namespace == "default":
        violations.append("VLeague must use a dedicated namespace.")

    secret_evidence = []
    for inspected in sorted(scope):
        approvals = [entry for entry in context.secret_inventory if entry.namespace == inspected]
        secret_evidence.extend(entry.model_dump() for entry in approvals)
        if any(entry.result == "FAIL" for entry in approvals):
            violations.append(
                f"{inspected}: manual Secret inventory identified incorrect placement."
            )
        elif not approvals:
            reviews.append(f"{inspected}: manual Secret inventory confirmation is missing.")
    governance = context.governance
    if not governance or governance.namespace != namespace:
        reviews.append(f"{namespace}: namespace governance confirmation is missing.")
    elif governance.result == "FAIL":
        violations.append(f"{namespace}: reviewer found inadequate namespace governance.")
    return finding(
        "4.6.4",
        namespace,
        timestamp,
        collection_errors(snapshot, {"read Namespace"}, namespace, inventory=True),
        violations,
        reviews,
        {
            "inspected_namespaces": sorted(scope),
            "inventory": inventory,
            "secret_inventory": secret_evidence,
            "governance": governance.model_dump() if governance else None,
            "pod_security_labels": snapshot.namespace_labels,
        },
        "VLeague resources use a dedicated namespace with reviewed inventory and governance.",
    )
