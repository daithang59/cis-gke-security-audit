import json
from dataclasses import dataclass

from cis_gke_audit.evaluation.evidence import fingerprint
from cis_gke_audit.evaluation.registry import RULES
from cis_gke_audit.reporting.comparison_input import (
    AutomatedFinding,
    AutomatedReport,
    ComparisonInput,
    ComparisonInputError,
    ManualFinding,
    ManualReport,
    Measurement,
    Scope,
    index_findings,
    read_record,
)
from cis_gke_audit.reporting.presentation import diagnostics

PROVENANCE_FIELDS = (
    "cli_commit",
    "manifest_revision",
    "app_commit",
    "web_digest",
    "api_digest",
    "policy_sha256",
)
SUPPLEMENTARY = ("cis_enforcement", "lab_default_deny", "lab_dry_run")
VOLATILE = {"timestamp", "run_id", "refresh_time", "uid", "owner_uid"}
MATCH = "Khớp"
DIFFERENT = "Có khác biệt"
PENDING = "Chưa đủ bằng chứng"
CONFIGURATION = "Khác cấu hình"


@dataclass(frozen=True)
class AuditInput:
    scope: Scope
    measurement: Measurement
    findings: dict[str, AutomatedFinding | ManualFinding]
    tool_version: str | None = None


def build_comparison(path):
    config = read_record(path, ComparisonInput, "Comparison input")
    inputs = {
        name: load_milestone(path.parent, name, getattr(config, name))
        for name in ("before", "after")
    }
    milestones = {}
    for name, runs in inputs.items():
        milestone = getattr(config, name)
        milestones[name] = {
            "confirmed_by": milestone.confirmed_by,
            "operation_evidence_refs": milestone.operation_evidence_refs,
            "sources": {
                method: {
                    "measurement": run.measurement.model_dump(mode="json"),
                    "target": run.scope.model_dump(),
                    "matches_target": run.scope == config.target,
                }
                for method, run in runs.items()
            },
        }

    rows = []
    for rule in RULES:
        row = {
            "cis_id": rule.cis_id,
            "title": rule.title,
            "level": rule.level,
            "assessment_type": rule.assessment_type,
        }
        for name, runs in inputs.items():
            matching = {
                method: compare_sources(
                    runs,
                    method,
                    rule.cis_id,
                    config.target,
                    milestones[name]["confirmed_by"],
                )
                for method in ("manual", "remote")
            }
            row[name] = {
                "results": {
                    method: summarize(run.findings.get(rule.cis_id)) for method, run in runs.items()
                },
                "agreement": matching,
            }
        row["change"] = compare_milestones(row, milestones, inputs)
        rows.append(row)

    return {
        "schema_version": "1.0",
        "purpose": config.purpose,
        "target": config.target.model_dump(),
        "milestones": milestones,
        "configuration_changes": configuration_changes(inputs),
        "control_count": len(rows),
        "rows": rows,
    }


def load_milestone(directory, name, milestone):
    runs = {}
    for method in ("manual", "local", "remote"):
        source = getattr(milestone, method)
        if source is None:
            continue
        label = f"{name.title()} {method}"
        if method == "manual":
            data = read_record(directory / source.path, ManualReport, label)
            runs[method] = AuditInput(
                data.target,
                source.measurement,
                index_findings(data.findings, label),
            )
        else:
            data = read_record(directory / source.path, AutomatedReport, label, json_only=True)
            try:
                scope = Scope.model_validate(
                    {key: data.cluster_info[key] for key in Scope.model_fields}
                )
                version = data.cluster_info["tool_version"]
                if not isinstance(version, str) or not version.strip():
                    raise ValueError("missing tool version")
            except (KeyError, ValueError) as exc:
                raise ComparisonInputError(f"{label}: invalid cluster_info.") from exc
            runs[method] = AuditInput(
                scope,
                source.measurement,
                index_findings(data.findings, label, complete=True),
                version,
            )
    return runs


def compare_sources(runs, method, cis_id, target, confirmed_by):
    local, other = runs.get("local"), runs.get(method)
    if other is None and method == "remote":
        return verdict(PENDING, "Chưa có kết quả Remote.")
    if not local or not other:
        return verdict(PENDING, "Cần xác nhận mốc đo và có kết quả từ cả hai nguồn.")
    if local.scope != target or other.scope != target:
        return verdict(
            CONFIGURATION, "Cụm, namespace hoặc phiên bản benchmark khác phạm vi đã chốt."
        )
    drift = differing_provenance(local, other)
    if method == "remote" and local.tool_version != other.tool_version:
        drift.append("tool_version")
    if drift:
        return verdict(CONFIGURATION, "Metadata khác nhau ở " + ", ".join(drift) + ".")
    if not confirmed_by:
        return verdict(PENDING, "Cần xác nhận mốc đo.")
    left, right = local.findings.get(cis_id), other.findings.get(cis_id)
    if left is None or right is None:
        return verdict(PENDING, "Biên bản của nguồn đối chiếu còn thiếu CIS ID này.")
    if resource_key(left) != resource_key(right):
        return verdict(DIFFERENT, "Phạm vi tài nguyên của control khác nhau.")
    if has_collection_error(left) or has_collection_error(right):
        return verdict(PENDING, "Có lỗi thu thập ảnh hưởng đến bằng chứng.")
    if left.status != right.status:
        explanation = "Trạng thái CIS khác nhau."
        if method == "manual" and left.status == "REVIEW":
            explanation = "Local đang REVIEW. Kiểm tra xác nhận còn thiếu trong policy và Evidence."
        return verdict(DIFFERENT, explanation)
    if cis_id == "4.3.2" and lab_status(left) != lab_status(right):
        return verdict(DIFFERENT, "Kết quả kiểm chứng default-deny khác nhau.")
    if method == "manual":
        review = right.evidence_review
        if review is None or review.local_evidence_sha256.removeprefix("sha256:") != digest(left):
            return verdict(PENDING, "Cần người kiểm tra xác nhận bằng chứng của đúng lượt Local.")
        return verdict(MATCH if review.result == "match" else DIFFERENT, review.note)
    left_evidence, right_evidence = canonical(left.evidence), canonical(right.evidence)
    if not left_evidence or not right_evidence:
        return verdict(PENDING, "Cần bằng chứng nghiệp vụ từ cả hai nguồn.")
    if left_evidence != right_evidence:
        fields = sorted(
            key
            for key in left_evidence.keys() | right_evidence.keys()
            if left_evidence.get(key) != right_evidence.get(key)
            or (key in left_evidence) != (key in right_evidence)
        )
        return verdict(DIFFERENT, "Bằng chứng khác nhau ở " + ", ".join(fields) + ".")
    return verdict(MATCH, "Cùng cấu hình, phạm vi, trạng thái và bằng chứng.")


def verdict(status, note):
    return {"status": status, "note": note}


def differing_provenance(left, right):
    return [
        field
        for field in PROVENANCE_FIELDS
        if getattr(left.measurement, field) != getattr(right.measurement, field)
    ]


def configuration_changes(inputs):
    before, after = (inputs[name].get("local") for name in ("before", "after"))
    if not before or not after:
        return {}
    return {
        key: {"before": getattr(before.measurement, key), "after": getattr(after.measurement, key)}
        for key in differing_provenance(before, after)
    }


def compare_milestones(row, milestones, inputs):
    if not all(milestones[name]["confirmed_by"] for name in ("before", "after")):
        return "Chờ xác nhận Before hoặc After."
    if not all(
        "local" in inputs[name] and milestones[name]["sources"]["local"]["matches_target"]
        for name in ("before", "after")
    ):
        return "Cần kết quả Local đúng phạm vi tại cả hai mốc."
    before, after = (row[name]["results"]["local"] for name in ("before", "after"))
    if "ERROR" in (before["status"], after["status"]):
        return "Chưa kết luận thay đổi do lỗi thu thập."
    change = f"{before['status']} → {after['status']}"
    if row["cis_id"] == "4.3.2":
        lab_before, lab_after = (entry["checks"]["lab_default_deny"] for entry in (before, after))
        if "ERROR" in (lab_before, lab_after):
            change += " · Lab chưa đủ bằng chứng do lỗi thu thập"
        else:
            change += f" · Lab {lab_before} → {lab_after}"
    return change


def canonical(value):
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items() if key not in VOLATILE}
    if isinstance(value, list):
        return sorted(
            (canonical(item) for item in value),
            key=lambda item: json.dumps(
                item,
                sort_keys=True,
                ensure_ascii=False,
            ),
        )
    return value


def resource_key(finding):
    resource = finding.resource
    if isinstance(finding, ManualFinding):
        resource = resource.model_dump()
    return resource["kind"], resource.get("namespace", ""), resource["name"]


def digest(finding):
    return fingerprint(
        {
            "cis_id": finding.cis_id,
            "status": finding.status,
            "resource": resource_key(finding),
            "evidence": canonical(finding.evidence),
        }
    )


def lab_status(finding):
    if isinstance(finding, ManualFinding):
        return finding.lab_default_deny.status
    return finding.evidence["lab_default_deny"]["status"]


def has_collection_error(finding):
    return finding.status == "ERROR" or (
        finding.cis_id == "4.3.2" and lab_status(finding) == "ERROR"
    )


def summarize(finding):
    if finding is None:
        return None
    scope = "/".join(part for part in resource_key(finding) if part)
    if isinstance(finding, ManualFinding):
        return {
            "status": finding.status,
            "scope": scope,
            "reason": finding.conclusion,
            "evidence_ref": finding.evidence_ref,
            "checked_by": finding.checked_by,
            "evidence_review": (
                finding.evidence_review.model_dump() if finding.evidence_review else None
            ),
            "checks": {
                key: getattr(finding, key).status
                for key in SUPPLEMENTARY
                if getattr(finding, key, None)
            },
            "check_refs": {
                key: getattr(finding, key).evidence_ref
                for key in SUPPLEMENTARY
                if getattr(finding, key, None)
            },
        }
    return {
        "status": finding.status,
        "scope": scope,
        "reason": finding.reason,
        "evidence_sha256": digest(finding),
        "diagnostics": diagnostics(finding.evidence),
        "checks": {
            key: finding.evidence[key]["status"]
            for key in SUPPLEMENTARY
            if isinstance(finding.evidence.get(key), dict) and finding.evidence[key].get("status")
        },
    }
