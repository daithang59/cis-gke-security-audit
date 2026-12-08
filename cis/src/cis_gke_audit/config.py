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


class ControlContext(BaseModel):
    default_account: DefaultAccountContext = Field(
        default_factory=DefaultAccountContext, alias="4.1.4"
    )


class Policy(BaseModel):
    schema_version: Literal["1.0"]
    environment: Environment
    workloads: Workloads = Field(default_factory=Workloads)
    controls_context: ControlContext = Field(default_factory=ControlContext)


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
    return policy
