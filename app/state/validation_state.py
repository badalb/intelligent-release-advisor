
from typing import TypedDict, NotRequired

from app.models.release_evidence import ReleaseEvidence

from app.models.release_report import ReleaseReport

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.validation_result import (
    ValidationIssue,
    ValidationResult,
)


class ValidationState(TypedDict):

    release: ReleaseEvidence

    report: ReleaseReport

    specialist_results: dict[
        str,
        SpecialistExecution,
    ]

    structure_issues: NotRequired[
        list[ValidationIssue]
    ]

    consistency_issues: NotRequired[
        list[ValidationIssue]
    ]

    validation_result: NotRequired[
        ValidationResult
    ]
