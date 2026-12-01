
from enum import Enum

from pydantic import BaseModel, ConfigDict

from app.models.agent_finding import SpecialistType


class SupervisorAction(str, Enum):

    DELEGATE = "DELEGATE"

    COMPLETE = "COMPLETE"


class InvestigationTask(BaseModel):

    model_config = ConfigDict(extra="forbid")

    specialist: SpecialistType

    objective: str

    reason: str


class InvestigationPlan(BaseModel):

    model_config = ConfigDict(extra="forbid")

    action: SupervisorAction

    reasoning: str

    tasks: list[InvestigationTask]
