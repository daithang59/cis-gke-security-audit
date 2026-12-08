import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from kubernetes import client
from requests import Timeout

from cis_gke_audit.collectors.gcp import SCANNING_APIS, GcpCollector, _cluster_fields
from cis_gke_audit.config import EsoApproval, Target, TrafficApproval, load_policy
from cis_gke_audit.models import CollectionError, Container, Resource, Snapshot, Workload
from cis_gke_audit.normalizers.workloads import normalize_container
from cis_gke_audit.rules import artifact_scanning, network, secret_delivery, storage

TARGET = Target("fixture-project", "fixture-cluster", "asia-southeast1-a", "vleague")
REPO = "projects/fixture-project/locations/asia-southeast1/repositories/vleague-images"
REGISTRY = "asia-southeast1-docker.pkg.dev/fixture-project/vleague-images"
DIGEST = "sha256:" + "a" * 64
KEY = "projects/fixture-project/locations/asia-southeast1/keyRings/ring/cryptoKeys/pd-key"
DRIVER = "pd.csi.storage.gke.io"
GSA = "sa-eso@fixture-project.iam.gserviceaccount.com"
NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def policy():
    return load_policy(Path(__file__).parents[1] / "fixtures/phase2-policy.yaml", TARGET)


@pytest.fixture
def snapshot():
    data = _cluster_fields(
        {
            "networkConfig": {"datapathProvider": "ADVANCED_DATAPATH"},
            "addonsConfig": {"networkPolicyConfig": {"disabled": True}},
            "workloadIdentityConfig": {"workloadPool": "fixture-project.svc.id.goog"},
        }
    )
    return Snapshot(cloud={("cluster", TARGET.cluster_name): data})


@pytest.mark.parametrize("disabled,status", [(False, "PASS"), (True, "FAIL")])
def test_legacy_network_requires_calico_and_addon(snapshot, policy, disabled, status):
    snapshot.cloud["cluster", TARGET.cluster_name].update(
        datapath="LEGACY_DATAPATH", provider="CALICO", network_enabled=True, addon_disabled=disabled
    )
    assert network.enforcement(snapshot, policy, NOW).status == status


@pytest.mark.parametrize("split", [False, True])
def test_default_deny_collects_separate_and_current_evidence(snapshot, policy, split):
    observed = network.default_deny(snapshot, policy, NOW)
    assert observed.status == "PASS"
    assert observed.evidence["lab_default_deny"]["status"] == "FAIL"
    snapshot.network_policies = (
        [
            {"name": direction, "podSelector": {}, "policyTypes": [direction]}
            for direction in ("Ingress", "Egress")
        ]
        if split
        else [{"name": "deny", "podSelector": {}, "policyTypes": ["Ingress", "Egress"]}]
    )
    snapshot.network_policies.append(
        {
            "name": "allow",
            "podSelector": {"matchLabels": {"app": "api"}},
            "policyTypes": ["Ingress"],
            "ingress": [{"ports": [{"port": 8080}]}],
        }
    )
    result = network.default_deny(snapshot, policy, NOW).evidence["lab_default_deny"]
    assert result["status"] == "REVIEW"
    policy.controls_context.network.traffic_test = TrafficApproval(
        manifest_revision=policy.source_control.manifest_revision,
        policy_fingerprint=result["policy_fingerprint"],
        approved_by="Reviewer",
        reason="Lab tests verified",
        evidence_ref="lab/results",
        flows=dict.fromkeys(network.REQUIRED_FLOWS, "PASS"),
    )
    assert (
        network.default_deny(snapshot, policy, NOW).evidence["lab_default_deny"]["status"] == "PASS"
    )
    policy.controls_context.network.traffic_test.flows["unapproved-to-postgres"] = "FAIL"
    assert (
        network.default_deny(snapshot, policy, NOW).evidence["lab_default_deny"]["status"] == "FAIL"
    )
    snapshot.network_policies[-1]["ingress"][0]["ports"][0]["port"] = 80
    assert (
        network.default_deny(snapshot, policy, NOW).evidence["lab_default_deny"]["status"]
        == "REVIEW"
    )


def test_secret_env_redacts_values_and_detects_both_sources(snapshot, policy):
    init = client.V1Container(
        name="init",
        env=[
            client.V1EnvVar(name="DATABASE_URL", value="literal-must-never-appear"),
            client.V1EnvVar(
                name="TOKEN",
                value_from=client.V1EnvVarSource(
                    secret_key_ref=client.V1SecretKeySelector(name="keys", key="token")
                ),
            ),
        ],
        env_from=[client.V1EnvFromSource(secret_ref=client.V1SecretEnvSource(name="extra"))],
    )
    normalized = normalize_container("init", init, None)
    mounted = Container("regular", "app", mounts=("secrets",))
    resource = Resource("Deployment", "vleague", "vleague-api")
    snapshot.workloads = [
        Workload(
            resource,
            None,
            None,
            containers=(normalized, mounted),
            secret_volumes={"secrets": ("mounted",)},
        )
    ]
    result = secret_delivery.environment_variables(snapshot, policy, NOW)
    evidence = json.dumps(result.evidence)
    assert result.status == "FAIL"
    assert all(value in evidence for value in ("secretRef", "secretKeyRef", "mounted"))
    assert "literal-must-never-appear" not in evidence
    snapshot.workloads = [
        Workload(resource, None, None, containers=(mounted,), secret_volumes={"secrets": ("keys",)})
    ]
    assert secret_delivery.environment_variables(snapshot, policy, NOW).status == "PASS"


def test_eso_requires_signoff_linked_to_observed_chain(snapshot, policy):
    context = policy.controls_context.eso
    context.expected_secret_store = "vleague/store"
    context.expected_external_secrets = ["vleague/api-sync", "vleague/pg-sync"]
    context.expected_gcp_service_account = GSA
    policy.workloads.application[0].expected_secret = "api-local"
    snapshot.eso_stores["store"] = {
        "project": TARGET.project_id,
        "service_account": "eso",
        "cluster": TARGET.cluster_name,
        "location": TARGET.location,
        "cluster_project": None,
        "static_auth": False,
        "ready": "True",
    }
    snapshot.account_identities["eso"] = GSA
    for name, secret in (("api", "api-local"), ("pg", "pg-local")):
        snapshot.external_secrets[f"{name}-sync"] = {
            "store": "store",
            "store_kind": "SecretStore",
            "target": secret,
            "remote_keys": [name],
            "other_sources": False,
            "ready": "True",
            "refresh_time": "2026-01-01T00:00:00Z",
            "generation": 1,
        }
        snapshot.cloud["secret metadata", name] = {"name": f"projects/123/secrets/{name}"}
    snapshot.databases["vleague-postgres"] = {"bootstrap_secret": "pg-local"}
    snapshot.workloads = [
        Workload(
            Resource("Deployment", "vleague", "vleague-web"),
            None,
            None,
            containers=(Container("regular", "web", mounts=("data",)),),
            secret_volumes={"data": ("api-local",)},
        )
    ]
    result = secret_delivery.external_storage(snapshot, policy, NOW)
    assert result.status == "REVIEW"
    context.signoff = EsoApproval(
        chain_fingerprint=result.evidence["chain_fingerprint"],
        result="PASS",
        approved_by="Reviewer",
        reason="Checked identity access",
        evidence_ref="lab/eso",
    )
    assert secret_delivery.external_storage(snapshot, policy, NOW).status == "PASS"
    api_sync = snapshot.external_secrets["api-sync"]
    api_sync["generation"] = 2
    assert secret_delivery.external_storage(snapshot, policy, NOW).status == "REVIEW"
    api_sync["ready"] = "False"
    assert secret_delivery.external_storage(snapshot, policy, NOW).status == "FAIL"


def test_scanning_resolves_tag_using_live_digest_and_excludes_third_party(snapshot, policy):
    image = f"{REGISTRY}/web:release"
    snapshot.workloads = [
        Workload(
            Resource("Deployment", "vleague", "vleague-web"),
            None,
            None,
            containers=(Container("regular", "web", image=image),),
        ),
        Workload(
            Resource("Pod", "vleague", "web-runtime"),
            None,
            None,
            owner=("Deployment", "vleague-web"),
            containers=(
                Container("regular", "web", image=image, image_id=DIGEST),
                Container("init", "metrics", image="registry.k8s.io/example:1"),
            ),
        ),
    ]
    policy.controls_context.images.excluded_third_party_image_prefixes = ["registry.k8s.io/"]
    snapshot.cloud["repository", REPO] = {"format": "DOCKER", "scanning": "SCANNING_ACTIVE"}
    for service in SCANNING_APIS:
        snapshot.cloud["service", f"{TARGET.project_id}/{service}"] = {"state": "ENABLED"}
    assert artifact_scanning.evaluate(snapshot, policy, NOW).status == "REVIEW"
    snapshot.cloud["image", f"{REPO}/web@{DIGEST}"] = {"uri": f"{REGISTRY}/web@{DIGEST}"}
    result = artifact_scanning.evaluate(snapshot, policy, NOW)
    assert result.status == "PASS"
    assert sum(item["excluded"] for item in result.evidence["images"]) == 1
    snapshot.cloud["repository", REPO]["scanning"] = "SCANNING_DISABLED"
    assert artifact_scanning.evaluate(snapshot, policy, NOW).status == "FAIL"


@pytest.mark.parametrize("scope", ["zones/asia-southeast1-a", "regions/asia-southeast1"])
def test_storage_verifies_existing_disk_and_pvc_binding(snapshot, policy, scope):
    policy.controls_context.storage.approved_kms_keys = [KEY]
    snapshot.storage_classes["pd-cmek"] = {"driver": DRIVER, "key": KEY}
    snapshot.databases["vleague-postgres"] = {
        "claims": ["pg-1"],
        "storage_class": "pd-cmek",
        "wal_storage_class": None,
    }
    snapshot.claims["pg-1"] = {
        "cluster": "vleague-postgres",
        "class": "pd-cmek",
        "volume": "pv-1",
        "phase": "Pending",
        "uid": "uid",
    }
    assert storage.evaluate(snapshot, policy, NOW).status == "REVIEW"
    handle = f"projects/fixture-project/{scope}/disks/disk"
    snapshot.claims["pg-1"]["phase"] = "Bound"
    snapshot.volumes["pv-1"] = {
        "class": "pd-cmek",
        "driver": DRIVER,
        "handle": handle,
        "claim_name": "pg-1",
        "claim_namespace": "vleague",
        "claim_uid": "uid",
    }
    snapshot.cloud["disk", handle] = {"key": KEY + "/cryptoKeyVersions/2"}
    assert storage.evaluate(snapshot, policy, NOW).status == "PASS"
    snapshot.cloud["disk", handle]["key"] = None
    assert storage.evaluate(snapshot, policy, NOW).status == "FAIL"


def test_gcp_timeout_is_sanitized_and_isolated(snapshot, policy):
    session = Mock()
    session.get.side_effect = Timeout("must-not-appear")
    collector = GcpCollector(snapshot, session)
    snapshot.cloud.clear()
    collector.collect_cluster(TARGET)
    result = network.enforcement(snapshot, policy, NOW)
    assert result.status == "ERROR"
    assert "must-not-appear" not in json.dumps(result.evidence)
    assert secret_delivery.environment_variables(snapshot, policy, NOW).status == "REVIEW"
    snapshot.errors.append(CollectionError("list NetworkPolicy", "HTTP 403", "vleague"))
    result = network.default_deny(snapshot, policy, NOW)
    assert result.evidence["lab_default_deny"]["status"] == "ERROR"
    assert session.get.call_args.kwargs["allow_redirects"] is False


def test_secret_manager_collector_keeps_metadata_and_uses_no_version_endpoint(snapshot, policy):
    policy.controls_context.eso.expected_secret_store = "vleague/store"
    policy.controls_context.eso.expected_external_secrets = ["vleague/sync"]
    snapshot.eso_stores["store"] = {"project": TARGET.project_id}
    snapshot.external_secrets["sync"] = {"store": "store", "remote_keys": ["fixture-secret"]}
    session = Mock()
    session.get.return_value.status_code = 200
    session.get.return_value.json.return_value = {
        "name": "projects/123/secrets/fixture-secret",
        "payload": {"data": "fixture-secret-value"},
    }
    collector = GcpCollector(snapshot, session)
    collector.collect_secrets(TARGET, policy)
    collector.collect_secrets(TARGET, policy)
    assert snapshot.cloud["secret metadata", "fixture-secret"] == {
        "name": "projects/123/secrets/fixture-secret"
    }
    session.get.assert_called_once_with(
        "https://secretmanager.googleapis.com/v1/projects/fixture-project/secrets/fixture-secret",
        timeout=(5, 20),
        params={"fields": "name"},
        allow_redirects=False,
    )


def test_gcp_retries_transient_throttling(snapshot, monkeypatch):
    snapshot.cloud.clear()
    pause = Mock()
    monkeypatch.setattr("cis_gke_audit.collectors.gcp.sleep", pause)
    throttled = Mock(status_code=429, headers={"Retry-After": "2"})
    success = Mock(status_code=200)
    success.json.return_value = {"networkConfig": {"datapathProvider": "ADVANCED_DATAPATH"}}
    session = Mock()
    session.get.side_effect = [throttled, success]
    GcpCollector(snapshot, session).collect_cluster(TARGET)
    assert snapshot.errors == []
    assert snapshot.cloud["cluster", TARGET.cluster_name]["datapath"] == "ADVANCED_DATAPATH"
    assert session.get.call_count == 2
    pause.assert_called_once_with(2)


def test_scanning_api_is_read_directly_for_repository_project(snapshot, policy):
    snapshot.workloads = [
        Workload(
            Resource("Deployment", "vleague", "vleague-web"),
            None,
            None,
            containers=(Container("regular", "web", image=f"{REGISTRY}/web@{DIGEST}"),),
        ),
    ]
    session = Mock()
    session.get.return_value.status_code = 200
    session.get.return_value.json.return_value = {"state": "DISABLED"}
    GcpCollector(snapshot, session).collect_images(policy)
    api_base = f"https://serviceusage.googleapis.com/v1/projects/{TARGET.project_id}/services/"
    assert [call.args[0] for call in session.get.call_args_list] == [
        api_base + service for service in SCANNING_APIS
    ]
    assert artifact_scanning.evaluate(snapshot, policy, NOW).status == "FAIL"
