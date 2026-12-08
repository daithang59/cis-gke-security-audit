from dataclasses import dataclass, field
from typing import Literal

Status = Literal["PASS", "FAIL", "REVIEW", "N/A", "ERROR"]
STATUSES: tuple[Status, ...] = ("PASS", "FAIL", "REVIEW", "N/A", "ERROR")


@dataclass(frozen=True)
class Rule:
    cis_id: str
    title: str
    level: int
    assessment_type: str
    page: int
    implemented: bool = False


@dataclass(frozen=True)
class Resource:
    kind: str
    namespace: str
    name: str
    uid: str | None = None


@dataclass(frozen=True)
class SecurityContext:
    non_root: bool | None = None
    uid: int | None = None
    seccomp: str | None = None
    localhost_profile: str | None = None
    privileged: bool | None = None
    allow_escalation: bool | None = None
    add_capabilities: tuple[str, ...] = ()
    drop_capabilities: tuple[str, ...] = ()


@dataclass(frozen=True)
class Container:
    category: str
    name: str
    mounts: tuple[str, ...] = ()
    security: SecurityContext = field(default_factory=SecurityContext)
    image: str | None = None
    image_id: str | None = None
    secret_env: tuple[tuple[str, str, str], ...] = ()
    sensitive_literals: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProjectedToken:
    volume: str
    audience: str | None


@dataclass(frozen=True)
class Workload:
    resource: Resource
    service_account: str | None
    automount: bool | None
    owner: tuple[str, str] | None = None
    cnpg_cluster: str | None = None
    security: SecurityContext = field(default_factory=SecurityContext)
    containers: tuple[Container, ...] = ()
    tokens: tuple[ProjectedToken, ...] = ()
    secret_volumes: dict[str, tuple[str, ...]] = field(default_factory=dict)
    claims: tuple[str, ...] = ()


@dataclass(frozen=True)
class Subject:
    kind: str
    name: str
    namespace: str = ""


@dataclass(frozen=True)
class Permission:
    api_groups: tuple[str, ...] = ()
    resources: tuple[str, ...] = ()
    verbs: tuple[str, ...] = ()
    resource_names: tuple[str, ...] = ()


@dataclass(frozen=True)
class Binding:
    resource: Resource
    role_kind: str
    role_name: str
    subjects: tuple[Subject, ...] = ()


@dataclass(frozen=True)
class CollectionError:
    operation: str
    category: str
    namespace: str = ""


@dataclass(frozen=True)
class InventoryItem:
    resource: Resource
    part_of: str | None = None
    cnpg_cluster: str | None = None
    owner_uid: str | None = None


@dataclass
class Snapshot:
    workloads: list[Workload] = field(default_factory=list)
    bindings: list[Binding] = field(default_factory=list)
    service_accounts: dict[str, bool | None] = field(default_factory=dict)
    errors: list[CollectionError] = field(default_factory=list)
    rbac_bindings: list[Binding] = field(default_factory=list)
    roles: dict[tuple[str, str, str], tuple[Permission, ...]] = field(default_factory=dict)
    namespace_labels: dict[str, str] = field(default_factory=dict)
    inventory: list[InventoryItem] = field(default_factory=list)
    network_policies: list[dict] = field(default_factory=list)
    eso_stores: dict[str, dict] = field(default_factory=dict)
    external_secrets: dict[str, dict] = field(default_factory=dict)
    account_identities: dict[str, str] = field(default_factory=dict)
    databases: dict[str, dict] = field(default_factory=dict)
    claims: dict[str, dict] = field(default_factory=dict)
    volumes: dict[str, dict] = field(default_factory=dict)
    storage_classes: dict[str, dict] = field(default_factory=dict)
    cloud: dict[tuple[str, str], dict | None] = field(default_factory=dict)


@dataclass(frozen=True)
class Finding:
    cis_id: str
    title: str
    level: int
    assessment_type: str
    resource: dict
    status: Status
    evidence: dict
    reason: str
    timestamp: str
