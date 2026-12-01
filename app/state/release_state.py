
from typing import TypedDict, NotRequired

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.release_report import (
    ReleaseReport,
)


class ReleaseState(TypedDict):

    release_id: str

    release: NotRequired[ReleaseEvidence]

    report: NotRequired[ReleaseReport]

    status: NotRequired[str]

    validation_errors: NotRequired[list[str]]
