import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock

from cis_gke_audit.audit import build_report
from cis_gke_audit.collectors.kubernetes import collect_resources
from cis_gke_audit.config import SecurityException, Target, load_policy
from cis_gke_audit.models import (
    Binding,
    Container,
    InventoryItem,
    Permission,
    ProjectedToken,
    Resource,
    SecurityContext,
    Snapshot,
    Subject,
    Workload,
)

TARGET = Target("fixture-project", "fixture-cluster", "asia-southeast1-a", "vleague")
POLICY = Path(__file__).parents[1] / "fixtures" / "phase2-policy.yaml"
STAMP = datetime(2026, 12, 8, tzinfo=UTC)
WEB = Resource("Deployment", "vleague", "vleague-web", "web-id")
POSTGRES = Resource("Pod", "vleague", "vleague-postgres-1", "pg-id")
PSS = "pod-security.kubernetes.io/enforce"
ESO = Subject("ServiceAccount", "external-secrets", "external-secrets")
GRANT = Permission(("",), ("secrets",), ("get",), ("example-target",))
ROLE = ("ClusterRole", "", "shared-reader")
POD_SECURITY = SecurityContext(non_root=True, uid=1000, seccomp="RuntimeDefault")
CONTAINER_SECURITY = SecurityContext(
    privileged=False, allow_escalation=False, drop_capabilities=("ALL",)
)


def good_snapshot():
    container = Container("regular", "main", security=CONTAINER_SECURITY)
    return Snapshot(
        [
            Workload(WEB, "web-sa", False, security=POD_SECURITY, containers=(container,)),
            Workload(
                POSTGRES,
                "postgres-sa",
                None,
                cnpg_cluster="vleague-postgres",
                security=POD_SECURITY,
                containers=(container,),
            ),
        ],
        service_accounts={"default": None, "web-sa": False, "postgres-sa": None},
        rbac_bindings=[
            Binding(Resource("RoleBinding", "vleague", "eso-reader"), ROLE[0], ROLE[2], (ESO,))
        ],
        roles={ROLE: (GRANT,)},
        namespace_labels={PSS: "baseline"},
        inventory=[
            InventoryItem(WEB, "vleague"),
            InventoryItem(POSTGRES, cnpg_cluster="vleague-postgres"),
        ],
    )


def findings(snapshot, policy=None):
    report = build_report(TARGET, policy or load_policy(POLICY, TARGET), snapshot, STAMP)
    return {finding["cis_id"]: finding for finding in report["findings"]}


def test_phase2_positive_fixture_and_original_assessment_labels():
    report = build_report(TARGET, load_policy(POLICY, TARGET), good_snapshot(), STAMP)
    evaluated = {item["cis_id"]: item for item in report["findings"]}
    for cis_id in ("4.1.2", "4.1.4", "4.1.5", "4.2.1", "4.6.3", "4.6.4"):
        assert evaluated[cis_id]["status"] == "PASS"
    assert {f["cis_id"] for f in report["findings"] if f["assessment_type"] == "Automated"} == {
        "4.1.4",
        "4.3.2",
        "4.4.1",
        "5.1.1",
    }


def test_rbac_approval_requires_same_scope_and_permissions():
    snapshot = good_snapshot()
    snapshot.roles[ROLE] = (replace(GRANT, resource_names=()),)
    assert findings(snapshot)["4.1.2"]["status"] == "REVIEW"
    binding = snapshot.rbac_bindings[0]
    snapshot.rbac_bindings = [
        replace(binding, resource=Resource("ClusterRoleBinding", "", "eso-reader"))
    ]
    grant = findings(snapshot)["4.1.2"]["evidence"]["grants"][0]
    assert grant["approval"] is None
    assert grant["access_namespace"] is None
    snapshot.rbac_bindings = [replace(binding, resource=Resource("RoleBinding", "other", "eso"))]
    assert findings(snapshot)["4.1.2"]["evidence"]["grants"] == []


def test_rbac_wildcard_and_default_group():
    snapshot = good_snapshot()
    snapshot.roles[ROLE] = (Permission(("*",), ("*",), ("*",)),)
    binding = snapshot.rbac_bindings[0]
    snapshot.rbac_bindings = [
        replace(binding, subjects=(Subject("User", "system:serviceaccount:vleague:web-sa"),))
    ]
    assert findings(snapshot)["4.1.2"]["status"] == "FAIL"
    snapshot.rbac_bindings = [
        replace(binding, subjects=(Subject("Group", "system:serviceaccounts:vleague"),))
    ]
    assert findings(snapshot)["4.1.2"]["status"] == "FAIL"


def test_projected_token_mount_and_kubernetes_service_account_precedence():
    snapshot = good_snapshot()
    web = snapshot.workloads[0]
    projection = ProjectedToken("custom-token", None)
    snapshot.workloads[0] = replace(web, automount=None, tokens=(projection,))
    assert findings(snapshot)["4.1.5"]["status"] == "PASS"
    container = replace(web.containers[0], mounts=("custom-token",))
    snapshot.workloads[0] = replace(web, tokens=(projection,), containers=(container,))
    assert findings(snapshot)["4.1.5"]["status"] == "FAIL"
    custom = replace(projection, audience="external-audience")
    snapshot.workloads[0] = replace(web, tokens=(custom,), containers=(container,))
    assert findings(snapshot)["4.1.5"]["status"] == "REVIEW"
    snapshot.workloads[0] = replace(web, automount=True)
    assert findings(snapshot)["4.1.5"]["status"] == "FAIL"


def test_pss_warn_and_dry_run_are_independent_of_cis_enforcement():
    snapshot = good_snapshot()
    snapshot.namespace_labels = {"pod-security.kubernetes.io/warn": "restricted"}
    assert findings(snapshot)["4.2.1"]["status"] == "FAIL"
    snapshot.namespace_labels = {PSS: "restricted"}
    finding = findings(snapshot)["4.2.1"]
    assert finding["status"] == "PASS"
    assert finding["evidence"]["lab_dry_run"]["status"] == "REVIEW"


def test_ephemeral_container_override_can_fail_hardened_context():
    snapshot = good_snapshot()
    web = snapshot.workloads[0]
    override = replace(CONTAINER_SECURITY, uid=0)
    debug = Container("ephemeral", "debug", security=override)
    snapshot.workloads[0] = replace(web, containers=(*web.containers, debug))
    finding = findings(snapshot)["4.6.3"]
    assert finding["status"] == "FAIL"
    assert any("ephemeral/debug" in violation for violation in finding["evidence"]["violations"])


def test_container_exception_expires_when_the_observed_value_changes():
    snapshot = good_snapshot()
    policy = load_policy(POLICY, TARGET)
    web = snapshot.workloads[0]
    security = replace(CONTAINER_SECURITY, add_capabilities=("NET_BIND_SERVICE",))
    snapshot.workloads[0] = replace(
        web, containers=(replace(web.containers[0], security=security),)
    )
    assert findings(snapshot, policy)["4.6.3"]["status"] == "REVIEW"
    policy.controls_context.hardened.approved_exceptions.append(
        SecurityException(
            kind=WEB.kind,
            namespace=WEB.namespace,
            name=WEB.name,
            container_category="regular",
            container_name="main",
            check="capabilities",
            observed_value='{"add":["NET_BIND_SERVICE"],"drop":["ALL"]}',
            reason="Fixture service listens on a low port",
            approved_by="Fixture reviewer",
            evidence_ref="fixture/container-policy",
        )
    )
    assert findings(snapshot, policy)["4.6.3"]["status"] == "PASS"
    changed = replace(security, add_capabilities=("CHOWN", "NET_BIND_SERVICE"))
    snapshot.workloads[0] = replace(web, containers=(replace(web.containers[0], security=changed),))
    assert findings(snapshot, policy)["4.6.3"]["status"] == "REVIEW"


def test_namespace_placement_follows_owner_uids_and_excludes_builtin_objects():
    snapshot = good_snapshot()
    snapshot.inventory.append(InventoryItem(Resource("Service", "default", "kubernetes")))
    assert findings(snapshot)["4.6.4"]["status"] == "PASS"
    unrelated = Resource("Deployment", "default", "unconfirmed")
    snapshot.inventory.append(InventoryItem(unrelated))
    assert findings(snapshot)["4.6.4"]["status"] == "REVIEW"
    misplaced = replace(WEB, namespace="default", uid="misplaced")
    child = Resource("ReplicaSet", "default", "child")
    snapshot.inventory.extend(
        [InventoryItem(misplaced), InventoryItem(child, owner_uid="misplaced")]
    )
    finding = findings(snapshot)["4.6.4"]
    assert finding["status"] == "FAIL"
    assert "default/ReplicaSet/child: VLeague resource." in finding["evidence"]["violations"]


def test_metadata_pagination_preserves_partial_inventory_and_confines_403():
    core, apps, batch, rbac, api = (Mock() for _ in range(5))
    empty = NS(items=[], metadata=NS(_continue=None))
    for group in (core, apps, batch, rbac):
        for method in (
            "list_namespaced_deployment",
            "list_namespaced_stateful_set",
            "list_namespaced_daemon_set",
            "list_namespaced_replica_set",
            "list_namespaced_replication_controller",
            "list_namespaced_job",
            "list_namespaced_cron_job",
            "list_namespaced_pod",
            "list_namespaced_service_account",
            "list_namespaced_role",
            "list_cluster_role",
            "list_namespaced_role_binding",
            "list_cluster_role_binding",
        ):
            getattr(group, method).return_value = empty
    core.read_namespace.return_value = NS(metadata=NS(labels={PSS: "baseline"}))
    core.list_namespaced_service_account.return_value = NS(
        items=[NS(metadata=NS(name="default"), automount_service_account_token=None)],
        metadata=NS(_continue=None),
    )
    api.configuration.host = "https://fixture.invalid"

    def respond(method, url, *, headers, **kwargs):
        assert method == "GET"
        assert "as=PartialObjectMetadataList" in headers["Accept"]
        assert "/secrets?" not in url
        items, metadata = None, {}
        if "/namespaces/default/configmaps?" in url:
            if "continue=" in url:
                return NS(status=403, data=b"must-not-appear")
            items = [
                {"metadata": {"name": "partial-object"}, "data": {"secret": "must-not-appear"}}
            ]
            metadata = {"continue": "next"}
        return NS(
            status=200,
            data=None,
            read=lambda: json.dumps(
                {"kind": "PartialObjectMetadataList", "items": items, "metadata": metadata}
            ).encode(),
        )

    api.rest_client.request.side_effect = respond
    snapshot = collect_resources("vleague", core, apps, batch, rbac, api)
    evaluated = findings(snapshot)
    assert evaluated["4.6.4"]["status"] == "ERROR"
    assert evaluated["4.2.1"]["status"] == "PASS"
    assert evaluated["4.1.4"]["status"] == "REVIEW"
    assert evaluated["4.6.4"]["evidence"]["collection_errors"] == [
        {"operation": "inventory ConfigMap", "category": "HTTP 403", "namespace": "default"}
    ]
    assert "partial-object" in json.dumps(evaluated)
    assert "must-not-appear" not in json.dumps(evaluated)
