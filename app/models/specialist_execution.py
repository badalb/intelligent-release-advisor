
from pydantic import BaseModel, Field, ConfigDict

from app.models.agent_finding import (
    SpecialistType,
    SpecialistReport,
)


class SpecialistExecution(BaseModel):

    model_config = ConfigDict(extra="forbid")

    specialist: SpecialistType

    report: SpecialistReport

    duration_seconds: float = Field(ge=0)

    tool_calls: int = Field(ge=0)

    successful_tool_calls: int = Field(ge=0)

    started_at: float

    completed_at: float
