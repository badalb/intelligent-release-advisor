
from enum import Enum

from pydantic import BaseModel, ConfigDict

from app.models.release_evidence import RiskLevel
from app.models.release_report import ReleaseFinding


class SpecialistType(str, Enum):

    CODE = "CODE"
    QUALITY = "QUALITY"
    SECURITY = "SECURITY"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    ROLLBACK = "ROLLBACK"


class SpecialistReport(BaseModel):

    model_config = ConfigDict(extra="forbid")

    release_id: str

    specialist: SpecialistType

    risk_level: RiskLevel

    summary: str

    blockers: list[ReleaseFinding]

    conditions: list[ReleaseFinding]

    positive_findings: list[str]

    missing_evidence: list[str]
