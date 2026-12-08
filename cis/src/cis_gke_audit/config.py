from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, Field, StrictBool, StringConstraints

NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@dataclass(frozen=True)
class Target:
    project_id: str
    cluster_name: str
    location: str
    namespace: str

    @property
    def kube_name(self) -> str:
        return f"gke_{self.project_id}_{self.location}_{self.cluster_name}"


class Environment(BaseModel):
    mode: Literal["STANDARD"]
    project_id: NonEmpty
    cluster_name: NonEmpty
    location: NonEmpty
    app_namespace: NonEmpty


class Application(BaseModel):
    kind: NonEmpty
    namespace: NonEmpty
    name: NonEmpty
    requires_k8s_api_token: StrictBool
    expected_secret: NonEmpty | None = None


class Database(BaseModel):
    cluster_name: NonEmpty
    namespace: NonEmpty
    requires_k8s_api_token: StrictBool


class Workloads(BaseModel):
    application: list[Application] = Field(default_factory=list)
    database: Database | None = None


class BindingException(BaseModel):
    kind: Literal["RoleBinding", "ClusterRoleBinding"]
    namespace: str = ""
    name: NonEmpty
    reason: NonEmpty
    approved_by: NonEmpty


class DefaultAccountContext(BaseModel):
    approved_default_bindings: list[BindingException] = Field(default_factory=list)
    default_token_disable_required: StrictBool = False


class Approval(BaseModel):
    approved_by: NonEmpty
    reason: NonEmpty
    evidence_ref: NonEmpty


class SecretGrantApproval(Approval):
    binding_kind: Literal["RoleBinding", "ClusterRoleBinding"]
    binding_namespace: str = ""
    binding_name: NonEmpty
    role_kind: Literal["Role", "ClusterRole"]
    role_name: NonEmpty
    subject_kind: Literal["ServiceAccount", "User", "Group"]
    subject_namespace: str = ""
    subject_name: NonEmpty
    api_groups: list[str]
    resources: list[NonEmpty]
    verbs: list[NonEmpty]
    resource_names: list[NonEmpty] = Field(default_factory=list)


class TokenApproval(Approval):
    kind: NonEmpty
    namespace: NonEmpty
    name: NonEmpty
    service_account: NonEmpty
    audiences: list[NonEmpty] = Field(default_factory=list)


class PodSecurityContext(BaseModel):
    target_namespace: NonEmpty | None = None
    minimum_enforce_level: Literal["baseline", "restricted"] = "baseline"
    require_dry_run_evidence: StrictBool = False
    dry_run: DryRunApproval | None = None


class DryRunApproval(Approval):
    namespace: NonEmpty
    profile: Literal["baseline", "restricted"]
    enforce_version: NonEmpty = "latest"
    manifest_revision: NonEmpty
    result: Literal["PASS", "FAIL"]


class SecretAccessContext(BaseModel):
    approved_grants: list[SecretGrantApproval] = Field(default_factory=list)
    identity_review: Approval | None = None


class TokenContext(BaseModel):
    approved_api_access: list[TokenApproval] = Field(default_factory=list)


class SecurityException(Approval):
    kind: NonEmpty
    namespace: NonEmpty
    name: NonEmpty
    container_category: Literal["regular", "init", "ephemeral"]
    container_name: NonEmpty
    check: Literal[
        "run_as_non_root", "privileged", "allow_privilege_escalation", "capabilities", "seccomp"
    ]
    observed_value: NonEmpty


class HardenedContext(BaseModel):
    approved_exceptions: list[SecurityException] = Field(default_factory=list)


class InventoryApproval(Approval):
    namespace: NonEmpty
    result: Literal["PASS", "FAIL"]


class NamespaceContext(BaseModel):
    secret_inventory: list[InventoryApproval] = Field(default_factory=list)
    governance: InventoryApproval | None = None


class TrafficApproval(Approval):
    manifest_revision: NonEmpty
    policy_fingerprint: NonEmpty
    flows: dict[str, Literal["PASS", "FAIL"]]


class NetworkContext(BaseModel):
    traffic_test: TrafficApproval | None = None


class EsoApproval(Approval):
    chain_fingerprint: NonEmpty
    result: Literal["PASS", "FAIL"]


class EsoContext(BaseModel):
    expected_secret_store: NonEmpty | None = None
    expected_external_secrets: list[NonEmpty] = Field(default_factory=list)
    expected_gcp_service_account: NonEmpty | None = None
    signoff: EsoApproval | None = None


class ImageContext(BaseModel):
    expected_repository: NonEmpty | None = None
    in_scope_workloads: list[NonEmpty] = Field(default_factory=list)
    excluded_third_party_image_prefixes: list[NonEmpty] = Field(default_factory=list)


class StorageContext(BaseModel):
    expected_storage_class: NonEmpty = "pd-cmek"
    approved_kms_keys: list[NonEmpty] = Field(default_factory=list)


class ControlContext(BaseModel):
    secret_access: SecretAccessContext = Field(default_factory=SecretAccessContext, alias="4.1.2")
    default_account: DefaultAccountContext = Field(
        default_factory=DefaultAccountContext, alias="4.1.4"
    )
    token: TokenContext = Field(default_factory=TokenContext, alias="4.1.5")
    pod_security: PodSecurityContext = Field(default_factory=PodSecurityContext, alias="4.2.1")
    network: NetworkContext = Field(default_factory=NetworkContext, alias="4.3.2")
    eso: EsoContext = Field(default_factory=EsoContext, alias="4.4.2")
    images: ImageContext = Field(default_factory=ImageContext, alias="5.1.1")
    storage: StorageContext = Field(default_factory=StorageContext, alias="5.9.1")
    hardened: HardenedContext = Field(default_factory=HardenedContext, alias="4.6.3")
    namespace: NamespaceContext = Field(default_factory=NamespaceContext, alias="4.6.4")


class SourceControl(BaseModel):
    manifest_revision: NonEmpty | None = None


class Policy(BaseModel):
    schema_version: Literal["1.0"]
    environment: Environment
    workloads: Workloads = Field(default_factory=Workloads)
    controls_context: ControlContext = Field(default_factory=ControlContext)
    source_control: SourceControl = Field(default_factory=SourceControl)


def load_policy(path: Path, target: Target) -> Policy:
    try:
        policy = Policy.model_validate(yaml.safe_load(path.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise ValueError("Cannot read a valid policy context (schema 1.0).") from exc
    environment = policy.environment
    if (
        environment.project_id,
        environment.cluster_name,
        environment.location,
        environment.app_namespace,
    ) != (
        target.project_id,
        target.cluster_name,
        target.location,
        target.namespace,
    ):
        raise ValueError("Policy environment does not match the requested GKE target.")
    if policy.controls_context.pod_security.target_namespace not in {None, target.namespace}:
        raise ValueError("Pod Security policy namespace does not match the requested GKE target.")
    return policy
