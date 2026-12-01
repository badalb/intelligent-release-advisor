
from typing import TypedDict, NotRequired

from app.models.release_evidence import ReleaseEvidence

from app.models.release_report import ReleaseReport

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.validation_result import (
    ValidationResult,
)


class WorkflowState(TypedDict):

    release_id: str

    release: NotRequired[ReleaseEvidence]

    report: NotRequired[ReleaseReport]

    specialist_results: NotRequired[
        dict[str, SpecialistExecution]
    ]

    execution_history: NotRequired[
        dict[str, SpecialistExecution]
    ]

    round_number: NotRequired[int]

    termination_reason: NotRequired[str]

    validation_result: NotRequired[
        ValidationResult
    ]

    validation_history: NotRequired[
        list[ValidationResult]
    ]

    reassessment_attempts: int

    status: NotRequired[str]

    validation_errors: NotRequired[list[str]]
