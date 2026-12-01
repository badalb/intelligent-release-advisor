
from pydantic import BaseModel, ConfigDict

from app.models.release_evidence import (
    ReleaseDecision,
    RiskLevel,
)


class ReleaseFinding(BaseModel):

    model_config = ConfigDict(extra="forbid")

    policy_id: str

    title: str

    description: str

    risk_level: RiskLevel

    evidence_ids: list[str]

    recommended_action: str


class ReleaseReport(BaseModel):

    model_config = ConfigDict(extra="forbid")

    release_id: str

    service_name: str

    version: str

    recommendation: ReleaseDecision

    risk_level: RiskLevel

    executive_summary: str

    blockers: list[ReleaseFinding]

    conditions: list[ReleaseFinding]

    positive_findings: list[str]

    required_actions: list[str]

    human_review_required: bool
