from dataclasses import asdict
from datetime import UTC, datetime

from cis_gke_audit import __version__
from cis_gke_audit.config import Policy, Target
from cis_gke_audit.models import STATUSES, Snapshot
from cis_gke_audit.rules.default_service_account import evaluate


def build_report(
    target: Target, policy: Policy, snapshot: Snapshot, timestamp: datetime | None = None
):
    timestamp = timestamp or datetime.now(UTC)
    finding = evaluate(snapshot, policy, timestamp)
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
        "summary": {status: int(status == finding.status) for status in STATUSES},
        "findings": [asdict(finding)],
    }
