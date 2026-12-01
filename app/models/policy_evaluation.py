
from enum import Enum

from pydantic import BaseModel, ConfigDict

from app.models.agent_finding import SpecialistType

from app.models.release_evidence import ReleaseDecision

from app.policies.policy_catalog import PolicySeverity


class PolicyMatch(BaseModel):

    model_config = ConfigDict(extra="forbid")

    policy_id: str

    specialist: SpecialistType

    severity: PolicySeverity

    description: str

    evidence_id: str


class PolicyEvaluation(BaseModel):

    model_config = ConfigDict(extra="forbid")

    release_id: str

    evaluated_policy_count: int

    blockers: list[PolicyMatch]

    conditions: list[PolicyMatch]

    decision: ReleaseDecision


class DiscrepancyType(str, Enum):

    MISSING_POLICY = "MISSING_POLICY"

    UNEXPECTED_POLICY = "UNEXPECTED_POLICY"

    INCORRECT_SEVERITY = "INCORRECT_SEVERITY"


class PolicyDiscrepancy(BaseModel):

    model_config = ConfigDict(extra="forbid")

    specialist: SpecialistType

    policy_id: str

    discrepancy_type: DiscrepancyType

    message: str


class ReconciliationResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    compliant: bool

    discrepancies: list[PolicyDiscrepancy]

    affected_specialists: list[SpecialistType]
