
from enum import Enum

from pydantic import BaseModel, ConfigDict

from app.models.agent_finding import SpecialistType


class ValidationOutcome(str, Enum):

    VALID = "VALID"

    CORRECTABLE = "CORRECTABLE"

    FATAL = "FATAL"


class ValidationIssue(BaseModel):

    model_config = ConfigDict(extra="forbid")

    code: str

    message: str

    outcome: ValidationOutcome

    specialist: SpecialistType | None = None

    policy_id: str | None = None


class ValidationResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    outcome: ValidationOutcome

    issues: list[ValidationIssue]

    affected_specialists: list[SpecialistType]
