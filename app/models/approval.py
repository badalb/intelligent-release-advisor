
from enum import Enum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models.release_evidence import (
    ReleaseDecision,
    RiskLevel,
)


class ApprovalAction(str, Enum):

    APPROVE = "APPROVE"
    REJECT = "REJECT"


class ApprovalStatus(str, Enum):

    NOT_STARTED = "NOT_STARTED"

    AWAITING_APPROVAL = "AWAITING_APPROVAL"

    APPROVED = "APPROVED"

    CONDITIONALLY_APPROVED = (
        "CONDITIONALLY_APPROVED"
    )

    REJECTED = "REJECTED"

    BLOCKED = "BLOCKED"

    ESCALATED = "ESCALATED"


class ApprovalRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    approval_id: str

    release_id: str

    service_name: str

    version: str

    recommendation: ReleaseDecision

    risk_level: RiskLevel

    executive_summary: str

    blocker_ids: list[str]

    condition_ids: list[str]

    required_actions: list[str]

    requested_at: str


class ApprovalDecision(BaseModel):

    model_config = ConfigDict(extra="forbid")

    approval_id: str = Field(min_length=1)

    action: ApprovalAction

    reviewer: str = Field(min_length=1)

    comments: str = Field(min_length=1)

    acknowledged_conditions: list[str] = (
        Field(default_factory=list)
    )

    @field_validator("reviewer", "comments")
    @classmethod
    def validate_non_blank(cls, value: str):

        value = value.strip()

        if not value:

            raise ValueError(
                "Value cannot be blank."
            )

        return value

    @model_validator(mode="after")
    def validate_conditions(self):

        if len(self.acknowledged_conditions) != len(
            set(self.acknowledged_conditions)
        ):

            raise ValueError(
                "Duplicate acknowledged conditions."
            )

        return self


class ApprovalRecord(BaseModel):

    model_config = ConfigDict(extra="forbid")

    approval_id: str

    release_id: str

    service_name: str

    version: str

    original_recommendation: ReleaseDecision

    final_status: ApprovalStatus

    decision: ApprovalDecision | None = None

    reason: str

    recorded_at: str
