from typing import Annotated, TypedDict
from operator import or_

from app.models.release_evidence import ReleaseEvidence
from app.models.agent_finding import (
    SpecialistType,
    SpecialistReport,
)
from app.models.specialist_execution import (
    SpecialistExecution,
)


class OptimizedState(TypedDict):
    release_id: str
    release: ReleaseEvidence

    specialist_results: Annotated[
        dict[str, SpecialistReport], or_
    ]

    execution_history: Annotated[
        dict[str, SpecialistExecution], or_
    ]


class OptimizedWorkerState(TypedDict):
    release: ReleaseEvidence
    specialist: SpecialistType