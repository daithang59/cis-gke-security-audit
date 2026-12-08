import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
from kubernetes.client.exceptions import ApiException
from typer.testing import CliRunner

from cis_gke_audit.audit import build_report
from cis_gke_audit.cli import app
from cis_gke_audit.collectors.kubernetes import collect_resources
from cis_gke_audit.config import BindingException, Target, load_policy
from cis_gke_audit.models import Binding, CollectionError, Resource, Snapshot, Workload

TARGET = Target("fixture-project", "fixture-cluster", "asia-southeast1-a", "vleague")
POLICY = Path(__file__).parents[1] / "fixtures" / "phase1-policy.yaml"
WEB = Resource("Deployment", "vleague", "vleague-web")
STAMP = datetime(2026, 1, 1, tzinfo=UTC)


def report(snapshot, policy=None):
    return build_report(TARGET, policy or load_policy(POLICY, TARGET), snapshot, STAMP)


@pytest.mark.parametrize(
    ("account", "automount", "expected"),
    [
        (None, False, "FAIL"),
        ("default", False, "FAIL"),
        ("web-sa", True, "FAIL"),
        ("web-sa", None, "FAIL"),
        ("web-sa", False, "PASS"),
    ],
)
def test_workload_account_and_token(account, automount, expected):
    snapshot = Snapshot([Workload(WEB, account, automount)], service_accounts={"default": True})
    result = report(snapshot)
    assert result["summary"][expected] == 1
    assert sum(result["summary"].values()) == 1


def test_bound_default_requires_approved_exception():
    role_binding = Binding(Resource("RoleBinding", "vleague", "allow-default"), "Role", "reader")
    snapshot = Snapshot(
        [Workload(WEB, "web-sa", False)],
        [role_binding],
        {"default": None},
    )
    policy = load_policy(POLICY, TARGET)
    assert report(snapshot, policy)["findings"][0]["status"] == "FAIL"
    policy.controls_context.default_account.approved_default_bindings.append(
        BindingException(
            kind="RoleBinding",
            namespace="vleague",
            name="allow-default",
            reason="Fixture justification",
            approved_by="Fixture reviewer",
        )
    )
    finding = report(snapshot, policy)["findings"][0]
    assert finding["status"] == "PASS"
    assert finding["evidence"]["bindings"][0]["exception"]["approved_by"] == "Fixture reviewer"


def test_unknown_token_requirement_and_empty_namespace_need_review():
    for workloads in ([], [Workload(Resource("Pod", "vleague", "unknown"), "app-sa", None)]):
        assert report(Snapshot(workloads))["findings"][0]["status"] == "REVIEW"


def test_pod_inherits_policy_from_deployment_through_replica_set():
    workloads = [
        Workload(WEB, "web-sa", False),
        Workload(
            Resource("ReplicaSet", "vleague", "web-rs"),
            "web-sa",
            False,
            owner=("Deployment", "vleague-web"),
        ),
        Workload(
            Resource("Pod", "vleague", "web-pod"), "web-sa", None, owner=("ReplicaSet", "web-rs")
        ),
    ]
    finding = report(Snapshot(workloads))["findings"][0]
    assert finding["status"] == "FAIL"
    assert finding["evidence"]["violations"] == [
        "Pod/web-pod: pod_spec_does_not_disable_token_automount"
    ]


def test_collector_keeps_pages_and_sanitizes_api_errors():
    def page(items=(), token=None):
        return NS(items=items, metadata=NS(_continue=token))

    core, apps, batch, rbac = (Mock() for _ in range(4))
    for api, methods in (
        (core, ["replication_controller", "pod", "service_account"]),
        (apps, ["deployment", "stateful_set", "daemon_set", "replica_set"]),
        (batch, ["job", "cron_job"]),
        (rbac, ["role_binding"]),
    ):
        for method in methods:
            getattr(api, f"list_namespaced_{method}").return_value = page()

    def pod(name):
        return NS(
            metadata=NS(name=name, namespace="vleague", uid=name, owner_references=[], labels={}),
            status=NS(phase="Running"),
            spec=NS(service_account_name="default", automount_service_account_token=None),
        )

    core.list_namespaced_pod.side_effect = [page([pod("one")], "next"), page([pod("two")])]
    rbac.list_cluster_role_binding.side_effect = ApiException(status=403, reason="fixture secret")
    snapshot = collect_resources("vleague", core, apps, batch, rbac)
    result = report(snapshot)
    assert [workload.resource.name for workload in snapshot.workloads] == ["one", "two"]
    assert core.list_namespaced_pod.call_args.kwargs["_continue"] == "next"
    assert result["summary"]["ERROR"] == 1
    assert "fixture secret" not in json.dumps(result)
    assert {"operation": "list ClusterRoleBinding", "category": "HTTP 403"} in (
        result["findings"][0]["evidence"]["collection_errors"]
    )


@pytest.mark.parametrize(("expected", "exit_code"), [("FAIL", 0), ("ERROR", 1)])
def test_audit_writes_reports_with_expected_exit_code(tmp_path, monkeypatch, expected, exit_code):
    snapshot = Snapshot([Workload(WEB, "default", False)], service_accounts={"default": True})
    if expected == "ERROR":
        snapshot.errors.append(CollectionError("list RoleBinding", "HTTP 403"))
    monkeypatch.setattr("cis_gke_audit.cli.collect", lambda *_: snapshot)
    argv = [
        "audit",
        "--project",
        TARGET.project_id,
        "--cluster",
        TARGET.cluster_name,
        "--location",
        TARGET.location,
        "--context-file",
        str(POLICY),
        "--out-dir",
        str(tmp_path),
    ]
    result = CliRunner().invoke(app, argv)
    assert result.exit_code == exit_code, result.output
    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert len(data["findings"]) == 1
    assert data["findings"][0]["status"] == expected
    assert f">{expected}</span>" in html
    assert "4.1.4" in html
    assert "4.1.5" not in html


def test_mismatched_policy_target_is_cli_error(tmp_path, monkeypatch):
    collector = Mock()
    monkeypatch.setattr("cis_gke_audit.cli.collect", collector)
    result = CliRunner().invoke(
        app,
        [
            "audit",
            "--project",
            "wrong-project",
            "--cluster",
            TARGET.cluster_name,
            "--location",
            TARGET.location,
            "--context-file",
            str(POLICY),
            "--out-dir",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 2
    collector.assert_not_called()
    assert not (tmp_path / "report.json").exists()
