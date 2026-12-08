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
class Workload:
    resource: Resource
    service_account: str | None
    automount: bool | None
    owner: tuple[str, str] | None = None
    cnpg_cluster: str | None = None


@dataclass(frozen=True)
class Binding:
    resource: Resource
    role_kind: str
    role_name: str


@dataclass(frozen=True)
class CollectionError:
    operation: str
    category: str


@dataclass
class Snapshot:
    workloads: list[Workload] = field(default_factory=list)
    bindings: list[Binding] = field(default_factory=list)
    service_accounts: dict[str, bool | None] = field(default_factory=dict)
    errors: list[CollectionError] = field(default_factory=list)
