import json
from copy import deepcopy

import pytest
import yaml
from typer.testing import CliRunner

from cis_gke_audit.cli import app
from cis_gke_audit.evaluation.registry import RULES
from cis_gke_audit.reporting.comparison import build_comparison, digest
from cis_gke_audit.reporting.comparison_input import AutomatedFinding
from cis_gke_audit.reporting.export import render_html

SCOPE = {
    "project_id": "fixture-project",
    "cluster_name": "fixture-cluster",
    "location": "asia-southeast1-a",
    "namespace": "vleague",
    "benchmark_version": "2.0.0",
    "mode": "STANDARD",
}
META = {
    "measured_at": "2026-01-01T00:00:00Z",
    "confirmed_by": "Fixture reviewer",
    "cli_commit": "a" * 40,
    "app_commit": "b" * 40,
    "manifest_revision": "baseline",
    "web_digest": "c" * 64,
    "api_digest": "d" * 64,
    "policy_sha256": "e" * 64,
}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def get_row(report, cis_id):
    return next(row for row in report["rows"] if row["cis_id"] == cis_id)


def automated_report(secret_delivery, lab_status):
    rows = []
    for rule in RULES:
        row = {
            "cis_id": rule.cis_id,
            "title": rule.title,
            "level": rule.level,
            "assessment_type": rule.assessment_type,
            "resource": {"kind": "Namespace", "name": "vleague"},
            "status": secret_delivery if rule.cis_id == "4.4.1" else "PASS",
            "reason": "Fixture observation.",
            "evidence": {"observed": ["api", "web"], "violations": []},
            "timestamp": "2026-01-01T00:00:00Z",
        }
        if rule.cis_id == "4.3.2":
            row["evidence"].update(
                cis_enforcement={"status": "PASS", "datapath": "V2"},
                lab_default_deny={"status": lab_status},
            )
        rows.append(row)
    return {
        "schema_version": "1.0",
        "cluster_info": {**SCOPE, "tool_version": "0.1.0"},
        "summary": {"PASS": 12 if secret_delivery == "PASS" else 11},
        "findings": rows,
    }


def manual_report(local):
    rows = []
    for entry in local["findings"]:
        finding = AutomatedFinding.model_validate(entry)
        row = {key: entry[key] for key in ("cis_id", "status", "resource")}
        row.update(
            checked_by="Fixture reviewer",
            conclusion="Checked independently.",
            evidence_ref="fixture/observations",
            evidence_review={
                "reviewer": "Fixture reviewer",
                "result": "match",
                "local_evidence_sha256": digest(finding),
                "note": "Independent evidence confirms the finding.",
            },
        )
        if entry["cis_id"] == "4.3.2":
            for key in ("cis_enforcement", "lab_default_deny"):
                row[key] = {
                    "status": entry["evidence"][key]["status"],
                    "evidence_ref": "fixture/net",
                }
        rows.append(row)
    return {"schema_version": "1.0", "target": SCOPE, "findings": rows}


@pytest.fixture
def inputs(tmp_path):
    manifest = {"schema_version": "1.0", "purpose": "fixture", "target": SCOPE}
    for stage, secret, lab in (("before", "FAIL", "FAIL"), ("after", "PASS", "PASS")):
        auto = automated_report(secret, lab)
        write_json(tmp_path / f"{stage}-local.json", auto)
        write_yaml(tmp_path / f"{stage}-manual.yaml", manual_report(auto))
        metadata = {**META, "manifest_revision": stage}
        manifest[stage] = {
            "confirmed_by": "Fixture owner",
            "local": {"path": f"{stage}-local.json", "measurement": metadata},
            "manual": {"path": f"{stage}-manual.yaml", "measurement": metadata.copy()},
        }
    path = tmp_path / "comparison.yaml"
    write_yaml(path, manifest)
    return manifest, path


def test_compare_outputs_twelve_controls_and_separate_lab_result(inputs):
    _, path = inputs
    output = path.parent / "output"
    result = CliRunner().invoke(app, ["compare", "--input", str(path), "--out-dir", str(output)])
    assert result.exit_code == 0, result.output
    report = json.loads((output / "comparison.json").read_text(encoding="utf-8"))
    assert report["control_count"] == len({row["cis_id"] for row in report["rows"]}) == 12
    assert get_row(report, "4.4.1")["change"] == "FAIL → PASS"
    row = get_row(report, "4.3.2")
    assert row["change"] == "PASS → PASS · Lab FAIL → PASS"
    assert row["before"]["agreement"]["manual"]["status"] == "Khớp"
    assert row["after"]["agreement"]["remote"]["note"] == "Chưa có kết quả Remote."
    assert report["configuration_changes"]["manifest_revision"] == {
        "before": "before",
        "after": "after",
    }
    html = (output / "comparison.html").read_text(encoding="utf-8")
    assert html.count('scope="row"') == 12
    assert "Lab default-deny" in html
    assert "Dữ liệu kiểm thử" in html


def test_remote_compares_evidence_independent_of_order_and_timestamp(inputs):
    manifest, path = inputs
    remote = automated_report("PASS", "PASS")
    remote["findings"].reverse()
    for row in remote["findings"]:
        row["timestamp"] = "2026-01-01T00:01:00Z"
        row["evidence"]["observed"].reverse()
        row["evidence"]["timestamp"] = "2026-01-01T00:01:00Z"
    row = next(item for item in remote["findings"] if item["cis_id"] == "4.4.1")
    row["evidence"]["observed"] = ["db"]
    write_json(path.parent / "remote.json", remote)
    manifest["after"]["remote"] = {
        "path": "remote.json",
        "measurement": manifest["after"]["local"]["measurement"].copy(),
    }
    write_yaml(path, manifest)
    report = build_comparison(path)
    assert get_row(report, "4.4.2")["after"]["agreement"]["remote"]["status"] == "Khớp"
    difference = get_row(report, "4.4.1")["after"]["agreement"]["remote"]
    assert difference["status"] == "Có khác biệt"
    assert "observed" in difference["note"]


def test_milestone_refuses_scope_or_policy_drift(inputs):
    manifest, path = inputs
    draft = manual_report(automated_report("PASS", "PASS"))
    draft["target"] = {**SCOPE, "location": "asia-southeast1-b"}
    write_yaml(path.parent / "after-manual.yaml", draft)
    report = build_comparison(path)
    assert report["rows"][0]["after"]["agreement"]["manual"]["status"] == "Khác cấu hình"
    draft["target"] = SCOPE
    write_yaml(path.parent / "after-manual.yaml", draft)
    manifest["after"]["manual"]["measurement"]["policy_sha256"] = "f" * 64
    write_yaml(path, manifest)
    diff = build_comparison(path)["rows"][0]["after"]["agreement"]["manual"]
    assert diff["status"] == "Khác cấu hình"
    assert "policy_sha256" in diff["note"]


def test_pending_before_stale_review_and_local_review(inputs):
    manifest, path = inputs
    draft = automated_report("PASS", "PASS")
    next(item for item in draft["findings"] if item["cis_id"] == "4.4.2").update(status="REVIEW")
    row = next(item for item in draft["findings"] if item["cis_id"] == "4.6.3")
    row["evidence"]["observed"] = ["changed"]
    write_json(path.parent / "after-local.json", draft)
    del manifest["before"]
    write_yaml(path, manifest)
    report = build_comparison(path)
    assert get_row(report, "4.4.1")["change"] == "Chờ xác nhận Before hoặc After."
    assert get_row(report, "4.6.3")["after"]["agreement"]["manual"]["status"] == (
        "Chưa đủ bằng chứng"
    )
    assert "Local đang REVIEW" in get_row(report, "4.4.2")["after"]["agreement"]["manual"]["note"]


def test_lab_collection_error_stays_inconclusive(inputs):
    _, path = inputs
    write_json(path.parent / "after-local.json", automated_report("PASS", "ERROR"))
    row = get_row(build_comparison(path), "4.3.2")
    assert row["after"]["results"]["local"]["status"] == "PASS"
    assert row["after"]["agreement"]["manual"]["status"] == "Chưa đủ bằng chứng"
    assert "Lab chưa đủ bằng chứng" in row["change"]


@pytest.mark.parametrize("error", ["duplicate", "missing", "invalid"])
def test_invalid_automated_input_returns_two_without_artifact(inputs, error):
    _, path = inputs
    data = automated_report("PASS", "PASS")
    local = path.parent / "after-local.json"
    if error == "invalid":
        local.write_text("{broken", encoding="utf-8")
    else:
        row = data["findings"].pop()
        if error == "duplicate":
            data["findings"].extend((row, deepcopy(row)))
        write_json(local, data)
    output = path.parent / "out"
    result = CliRunner().invoke(app, ["compare", "--input", str(path), "--out-dir", str(output)])
    assert result.exit_code == 2
    assert not output.exists()


def test_audit_html_shows_decisive_diagnostics_and_escapes_values():
    report = automated_report("FAIL", "FAIL")
    report["findings"][0]["evidence"].update(
        violations=["<script>unsafe</script>"],
        review_items=["Reviewer sign-off is missing."],
        collection_errors=[{"operation": "list SecretStore", "category": "HTTP 403"}],
    )
    html = render_html(report, "report", execution="Remote CLI")
    assert "CIS Manual" in html and "Execution - Remote CLI" in html
    assert "Reviewer sign-off is missing." in html and "list SecretStore - HTTP 403" in html
    assert "<script>unsafe</script>" not in html
    assert "width:4.75rem" in html
    assert "fixture-project" in html and "v0.1.0" in html
    assert "Gợi ý khắc phục:" in html
    assert ".ERROR { color:#6b21a8" in html


def test_comparison_html_surfaces_summary_and_remote_column(inputs):
    manifest, path = inputs
    remote = automated_report("PASS", "PASS")
    write_json(path.parent / "after-remote.json", remote)
    manifest["after"]["remote"] = {
        "path": "after-remote.json",
        "measurement": manifest["after"]["local"]["measurement"].copy(),
    }
    write_yaml(path, manifest)
    report = build_comparison(path)
    html = render_html(report, "comparison")
    assert "Before (Baseline)" in html and "After (Hardened)" in html
    assert '<th scope="col">After Remote</th>' in html
    assert '<th scope="col">Before Remote</th>' not in html
    assert "Remote/Local" in html


def test_comparison_html_hides_misleading_pending_labels_when_data_exists(inputs):
    manifest, path = inputs
    before_remote = automated_report("FAIL", "FAIL")
    write_json(path.parent / "before-remote.json", before_remote)
    manifest["before"] = {
        "remote": {
            "path": "before-remote.json",
            "measurement": manifest["before"]["local"]["measurement"].copy(),
        }
    }
    manifest["after"].pop("confirmed_by", None)
    write_yaml(path, manifest)
    report = build_comparison(path)
    html = render_html(report, "comparison")
    assert "Chờ xác nhận mốc đo." not in html
    assert "Chờ xác nhận Before hoặc After" not in html
    assert "Chưa đủ bằng chứng" not in html
    assert "Chưa có kết quả Remote." not in html
    assert '<th scope="col">Before Remote</th>' in html
    assert '<th scope="col">Before Manual</th>' not in html
    assert '<th scope="col">Before Local</th>' not in html
    assert '<th scope="col">After Manual</th>' in html
    assert '<th scope="col">After Local</th>' in html
    assert "FAIL → PASS" in html
    assert "PASS → PASS · Lab FAIL → PASS" in html
