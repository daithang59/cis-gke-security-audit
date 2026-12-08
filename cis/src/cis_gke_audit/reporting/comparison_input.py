import json
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from cis_gke_audit.config import NonEmpty
from cis_gke_audit.evaluation.registry import RULES_BY_ID
from cis_gke_audit.models import Status

Digest = Annotated[str, StringConstraints(pattern=r"^(?:sha256:)?[a-f0-9]{64}$")]
GitCommit = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{40}(?:[a-f0-9]{24})?$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scope(Record):
    project_id: NonEmpty
    cluster_name: NonEmpty
    location: NonEmpty
    namespace: NonEmpty
    benchmark_version: NonEmpty = "2.0.0"
    mode: Literal["STANDARD"] = "STANDARD"


class Measurement(Record):
    measured_at: datetime
    confirmed_by: NonEmpty
    cli_commit: GitCommit
    manifest_revision: NonEmpty
    app_commit: GitCommit
    web_digest: Digest
    api_digest: Digest
    policy_sha256: Digest

    @model_validator(mode="after")
    def normalize(self):
        if self.measured_at.utcoffset() is None:
            raise ValueError("measured_at must include a timezone")
        for key in ("web_digest", "api_digest", "policy_sha256"):
            setattr(self, key, getattr(self, key).removeprefix("sha256:"))
        return self


class Source(Record):
    path: Path
    measurement: Measurement


class Milestone(Record):
    confirmed_by: NonEmpty | None = None
    manual: Source | None = None
    local: Source | None = None
    remote: Source | None = None
    operation_evidence_refs: list[NonEmpty] = Field(default_factory=list)


class ComparisonInput(Record):
    schema_version: Literal["1.0"]
    purpose: Literal["experiment", "fixture"] = "experiment"
    target: Scope
    before: Milestone = Field(default_factory=Milestone)
    after: Milestone = Field(default_factory=Milestone)

    @model_validator(mode="after")
    def validate_benchmark(self):
        if self.target.benchmark_version != "2.0.0":
            raise ValueError("Comparison target must use CIS GKE Standard v2.0.0")
        return self


class ResourceScope(Record):
    kind: NonEmpty
    name: NonEmpty
    namespace: str = ""


class LabResult(Record):
    status: Status
    evidence_ref: NonEmpty


class EvidenceReview(Record):
    reviewer: NonEmpty
    local_evidence_sha256: Digest
    result: Literal["match", "different"]
    note: NonEmpty


class ManualFinding(Record):
    cis_id: NonEmpty
    resource: ResourceScope
    status: Status
    conclusion: NonEmpty
    evidence_ref: NonEmpty
    checked_by: NonEmpty
    evidence_review: EvidenceReview | None = None
    cis_enforcement: LabResult | None = None
    lab_default_deny: LabResult | None = None

    @model_validator(mode="after")
    def validate_network_results(self):
        if self.cis_id == "4.3.2":
            if self.cis_enforcement is None or self.lab_default_deny is None:
                raise ValueError("Manual 4.3.2 requires both network results")
            if self.cis_enforcement.status != self.status:
                raise ValueError("Manual 4.3.2 status must equal CIS enforcement")
        elif self.cis_enforcement or self.lab_default_deny:
            raise ValueError("Only 4.3.2 accepts separate network results")
        return self


class ManualReport(Record):
    schema_version: Literal["1.0"]
    target: Scope
    findings: list[ManualFinding]


class AutomatedFinding(BaseModel):
    cis_id: NonEmpty
    resource: dict
    status: Status
    evidence: dict
    reason: NonEmpty

    @model_validator(mode="after")
    def validate_scope(self):
        ResourceScope.model_validate(
            {
                key: self.resource[key]
                for key in ("kind", "name", "namespace")
                if key in self.resource
            }
        )
        if self.cis_id == "4.3.2":
            cis = self.evidence.get("cis_enforcement")
            lab = self.evidence.get("lab_default_deny")
            if (
                not isinstance(cis, dict)
                or cis.get("status") != self.status
                or not isinstance(lab, dict)
                or lab.get("status") not in ("PASS", "FAIL", "REVIEW", "N/A", "ERROR")
            ):
                raise ValueError("Automated 4.3.2 requires consistent CIS and lab results")
        return self


class AutomatedReport(BaseModel):
    schema_version: Literal["1.0"]
    cluster_info: dict
    findings: list[AutomatedFinding]


class ComparisonInputError(ValueError):
    pass


def read_record(path, model, label, *, json_only=False):
    try:
        value = path.read_text(encoding="utf-8-sig")
        data = (
            json.loads(value, parse_constant=invalid_number) if json_only else yaml.safe_load(value)
        )
        return model.model_validate(data)
    except (OSError, ValueError, yaml.YAMLError, RecursionError) as exc:
        raise ComparisonInputError(f"{label}: unreadable file or invalid schema.") from exc


def invalid_number(_):
    raise ValueError("nonfinite JSON number")


def index_findings(findings, label, *, complete=False):
    index = {}
    for finding in findings:
        key = finding.cis_id
        if key not in RULES_BY_ID:
            raise ComparisonInputError(f"{label}: unknown CIS ID.")
        if key in index:
            raise ComparisonInputError(f"{label}: duplicate CIS ID {key}.")
        index[key] = finding
    if complete and (missing := RULES_BY_ID.keys() - index.keys()):
        raise ComparisonInputError(f"{label}: missing CIS IDs {', '.join(sorted(missing))}.")
    return index
