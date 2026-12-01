
from typing import NotRequired

from app.state.workflow_state import WorkflowState

from app.models.policy_evaluation import (
    PolicyEvaluation,
    ReconciliationResult,
)


class EnforcedState(WorkflowState):

    policy_evaluation: NotRequired[
        PolicyEvaluation
    ]

    reconciliation: NotRequired[
        ReconciliationResult
    ]

    reconciliation_history: NotRequired[
        list[ReconciliationResult]
    ]

    normalization_history: NotRequired[
        list[str]
    ]

    reflection_attempts: int

    enforcement_errors: NotRequired[
        list[str]
    ]
