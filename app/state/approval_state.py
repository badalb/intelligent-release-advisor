
from typing import NotRequired

from app.state.enforced_state import (
    EnforcedState,
)

from app.models.approval import (
    ApprovalRequest,
    ApprovalDecision,
    ApprovalRecord,
    ApprovalStatus,
)


class ApprovalState(EnforcedState):

    approval_status: NotRequired[
        ApprovalStatus
    ]

    approval_request: NotRequired[
        ApprovalRequest
    ]

    approval_decision: NotRequired[
        ApprovalDecision
    ]

    approval_record: NotRequired[
        ApprovalRecord
    ]

    approval_errors: NotRequired[
        list[str]
    ]
