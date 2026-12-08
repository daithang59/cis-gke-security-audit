from dataclasses import asdict
from datetime import UTC, datetime

from cis_gke_audit import __version__
from cis_gke_audit.config import Policy, Target
from cis_gke_audit.models import STATUSES, Snapshot
from cis_gke_audit.rules import (
    artifact_scanning,
    default_service_account,
    namespaces,
    network,
    secret_access,
    secret_delivery,
    security_contexts,
    service_account_tokens,
    storage,
)

EVALUATORS = (
    secret_access.evaluate,
    default_service_account.evaluate,
    service_account_tokens.evaluate,
    namespaces.evaluate_pod_security,
    network.enforcement,
    network.default_deny,
    secret_delivery.environment_variables,
    secret_delivery.external_storage,
    security_contexts.evaluate,
    namespaces.evaluate_placement,
    artifact_scanning.evaluate,
    storage.evaluate,
)


def build_report(
    target: Target, policy: Policy, snapshot: Snapshot, timestamp: datetime | None = None
):
    timestamp = timestamp or datetime.now(UTC)
    findings = [evaluate(snapshot, policy, timestamp) for evaluate in EVALUATORS]
    return {
        "schema_version": "1.0",
        "cluster_info": {
            "project_id": target.project_id,
            "cluster_name": target.cluster_name,
            "location": target.location,
            "namespace": target.namespace,
            "mode": "STANDARD",
            "benchmark_version": "2.0.0",
            "timestamp": timestamp.isoformat(),
            "tool_version": __version__,
        },
        "summary": {
            status: sum(finding.status == status for finding in findings) for status in STATUSES
        },
        "findings": [asdict(finding) for finding in findings],
    }
