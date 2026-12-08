from dataclasses import replace

from cis_gke_audit.evaluation.evidence import fingerprint
from cis_gke_audit.evaluation.findings import collection_errors, finding

REQUIRED_FLOWS = {
    "dns",
    "traefik-to-app",
    "api-to-postgres",
    "migration-to-postgres",
    "cnpg-operator-to-postgres",
    "postgres-to-kubernetes-api",
    "unapproved-to-postgres",
}


def enforcement(snapshot, policy, timestamp):
    env = policy.environment
    name, namespace = env.cluster_name, env.app_namespace
    cluster = snapshot.cloud.get(("cluster", name))
    errors = collection_errors(snapshot, {f"GCP cluster/{name}"}, namespace, kubernetes=False)
    violations = []
    if cluster is None:
        if ("cluster", name) in snapshot.cloud and not errors:
            errors.append({"operation": f"GCP cluster/{name}", "category": "resource not found"})
    elif not (
        cluster["datapath"] == "ADVANCED_DATAPATH"
        or cluster["datapath"] in (None, "LEGACY_DATAPATH")
        and cluster["provider"] == "CALICO"
        and cluster["network_enabled"] is True
        and cluster["addon_disabled"] is False
    ):
        violations.append("The cluster does not meet either NetworkPolicy enforcement path.")
    return finding(
        "4.3.1",
        namespace,
        timestamp,
        errors,
        violations,
        ["Cluster configuration is unavailable."] if cluster is None and not errors else [],
        {"cluster": cluster},
        "A supported GKE NetworkPolicy enforcement mechanism is enabled.",
        resource={"kind": "GKE Cluster", "name": name},
    )


def default_deny(snapshot, policy, timestamp):
    cis = enforcement(snapshot, policy, timestamp)
    namespace = policy.environment.app_namespace
    policies = sorted(snapshot.network_policies, key=lambda item: item["name"])
    policy_hash = fingerprint(policies)
    coverage = {"Ingress": [], "Egress": []}
    for item in policies:
        selector = item.get("podSelector")
        if selector is None or selector.get("matchLabels") or selector.get("matchExpressions"):
            continue
        types = item.get("policyTypes") or (
            ("Ingress", "Egress") if item.get("egress") else ("Ingress",)
        )
        for direction in coverage:
            if direction in types and not item.get(direction.lower()):
                coverage[direction].append(item["name"])

    tests = policy.controls_context.network.traffic_test
    revision = policy.source_control.manifest_revision
    matching_tests = bool(
        tests
        and revision
        and tests.manifest_revision == revision
        and tests.policy_fingerprint == policy_hash
    )
    errors = collection_errors(snapshot, {"list NetworkPolicy"}, namespace)
    violations = [
        f"Missing namespace-wide default deny for {key}."
        for key, matches in coverage.items()
        if not matches
    ]
    if cis.status == "FAIL":
        violations.append("NetworkPolicy enforcement is disabled.")
    if cis.status == "ERROR":
        errors.extend(cis.evidence["collection_errors"])
    reviews = []
    if cis.status == "REVIEW":
        reviews.append("NetworkPolicy enforcement must be verified.")
    if matching_tests:
        violations.extend(
            f"Unexpected traffic result for {flow}."
            for flow in sorted(REQUIRED_FLOWS)
            if tests.flows.get(flow) == "FAIL"
        )
        reviews.extend(
            f"Missing traffic result for {flow}."
            for flow in sorted(REQUIRED_FLOWS)
            if flow not in tests.flows
        )
    else:
        reviews.append("Traffic evidence must match the observed policies and manifest revision.")
    lab = finding(
        "4.3.2",
        namespace,
        timestamp,
        errors,
        violations,
        reviews,
        {
            "coverage": coverage,
            "policy_fingerprint": policy_hash,
            "manifest_revision": revision,
            "traffic_test": tests.model_dump() if matching_tests else None,
        },
        "Namespace-wide default deny and approved traffic tests both passed.",
    )
    return replace(
        lab,
        resource={"kind": "Namespace", "name": namespace},
        status=cis.status,
        reason=cis.reason,
        evidence={
            "cis_enforcement": {"status": cis.status, "reason": cis.reason, **cis.evidence},
            "lab_default_deny": {"status": lab.status, "reason": lab.reason, **lab.evidence},
        },
    )
