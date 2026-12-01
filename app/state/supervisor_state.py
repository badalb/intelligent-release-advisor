
from typing import (
    Annotated,
    TypedDict,
    NotRequired,
)

from app.models.release_evidence import ReleaseEvidence

from app.models.release_report import ReleaseReport

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.investigation_plan import (
    InvestigationTask,
    InvestigationPlan,
)


def merge_executions(
    existing: dict[str, SpecialistExecution],
    incoming: dict[str, SpecialistExecution],
) -> dict[str, SpecialistExecution]:

    merged = dict(existing)

    for key, execution in incoming.items():

        current = merged.get(key)

        if current is None:

            merged[key] = execution

        elif execution.completed_at >= current.completed_at:

            merged[key] = execution

    return merged


def merge_history(
    existing: dict[str, SpecialistExecution],
    incoming: dict[str, SpecialistExecution],
) -> dict[str, SpecialistExecution]:

    return {
        **existing,
        **incoming,
    }


class SupervisorState(TypedDict):

    release_id: str

    release: NotRequired[ReleaseEvidence]

    specialist_results: Annotated[
        dict[str, SpecialistExecution],
        merge_executions,
    ]

    execution_history: Annotated[
        dict[str, SpecialistExecution],
        merge_history,
    ]

    round_number: int

    plan: NotRequired[InvestigationPlan]

    report: NotRequired[ReleaseReport]

    status: NotRequired[str]

    validation_errors: NotRequired[list[str]]

    termination_reason: NotRequired[str]


class WorkerState(TypedDict):

    release: ReleaseEvidence

    task: InvestigationTask

    round_number: int

    previous_execution: NotRequired[SpecialistExecution]
