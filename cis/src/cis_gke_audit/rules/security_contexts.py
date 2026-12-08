import json
from dataclasses import asdict

from cis_gke_audit.evaluation.findings import WORKLOAD_OPERATIONS, collection_errors, finding


def _inherit(container_value, pod_value):
    return container_value if container_value is not None else pod_value


def _checks(pod, container):
    non_root = _inherit(container.non_root, pod.non_root)
    uid = _inherit(container.uid, pod.uid)
    seccomp = container if container.seccomp is not None else pod
    return (
        (
            "run_as_non_root",
            {"runAsNonRoot": non_root, "runAsUser": uid},
            uid == 0 or non_root is False,
            non_root is True and uid != 0,
        ),
        (
            "privileged",
            container.privileged,
            container.privileged is True,
            container.privileged is False,
        ),
        (
            "allow_privilege_escalation",
            container.allow_escalation,
            container.allow_escalation is True,
            container.allow_escalation is False,
        ),
        (
            "capabilities",
            {"add": container.add_capabilities, "drop": container.drop_capabilities},
            "ALL" in container.add_capabilities,
            "ALL" in container.drop_capabilities and not container.add_capabilities,
        ),
        (
            "seccomp",
            {"type": seccomp.seccomp, "localhostProfile": seccomp.localhost_profile},
            seccomp.seccomp == "Unconfined",
            seccomp.seccomp == "RuntimeDefault",
        ),
    )


def evaluate(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    exceptions = policy.controls_context.hardened.approved_exceptions
    workloads, violations, reviews = [], [], []
    for item in sorted(
        snapshot.workloads, key=lambda entry: (entry.resource.kind, entry.resource.name)
    ):
        resource = item.resource
        if resource.namespace != namespace:
            continue
        containers = []
        for container in item.containers:
            checks = {}
            for name, value, invalid, hardened in _checks(item.security, container.security):
                observed = json.dumps(value, sort_keys=True, separators=(",", ":"))
                approval = next(
                    (
                        entry
                        for entry in exceptions
                        if (entry.kind, entry.namespace, entry.name)
                        == (resource.kind, namespace, resource.name)
                        and (entry.container_category, entry.container_name)
                        == (container.category, container.name)
                        and (entry.check, entry.observed_value) == (name, observed)
                    ),
                    None,
                )
                label = f"{resource.kind}/{resource.name}/{container.category}/{container.name}"
                if invalid:
                    violations.append(f"{label}: {name} violates the hardening policy.")
                    status = "FAIL"
                elif not hardened and not approval:
                    reviews.append(f"{label}: confirm or harden {name}.")
                    status = "REVIEW"
                else:
                    status = "PASS"
                checks[name] = {
                    "value": value,
                    "status": status,
                    "approval_value": observed,
                    "approval": approval.model_dump() if approval and not invalid else None,
                }
            containers.append(
                {"category": container.category, "name": container.name, "checks": checks}
            )
        if not containers:
            reviews.append(f"{resource.kind}/{resource.name}: container configuration is missing.")
        workloads.append({"resource": asdict(resource), "containers": containers})
    if not workloads:
        reviews.append("No in-scope workload was found.")
    return finding(
        "4.6.3",
        namespace,
        timestamp,
        collection_errors(snapshot, WORKLOAD_OPERATIONS, namespace),
        violations,
        reviews,
        {"workloads": workloads},
        "Observed Pod and container security contexts satisfy the lab hardening checks.",
    )
