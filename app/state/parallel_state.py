
import operator

from typing import (
    Annotated,
    TypedDict,
    NotRequired,
)

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.release_report import (
    ReleaseReport,
)

from app.models.specialist_execution import (
    SpecialistExecution,
)


class ParallelReleaseState(TypedDict):

    release_id: str

    release: NotRequired[ReleaseEvidence]

    specialist_executions: Annotated[
        list[SpecialistExecution],
        operator.add,
    ]

    report: NotRequired[ReleaseReport]

    status: NotRequired[str]

    validation_errors: NotRequired[list[str]]
