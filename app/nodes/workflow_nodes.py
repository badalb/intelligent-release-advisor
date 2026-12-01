
from langchain_core.runnables import RunnableConfig

from app.config import get_settings

from app.models.investigation_plan import (
    InvestigationTask,
)

from app.models.validation_result import (
    ValidationOutcome,
    ValidationIssue,
    ValidationResult,
)

from app.state.workflow_state import WorkflowState

from app.graphs.supervisor_graph import (
    create_supervisor_graph,
)

from app.nodes.supervisor_nodes import (
    execute_worker,
)

from app.services.risk_aggregator import (
    RiskAggregator,
)


def investigate(
    state: WorkflowState,
    config: RunnableConfig,
) -> dict:

    graph = create_supervisor_graph()

    # Explicit parent-to-child state mapping.

    child_input = {
        "release_id": state["release_id"],
        "round_number": 0,
        "specialist_results": {},
        "execution_history": {},
    }

    result = graph.invoke(
        child_input,
        config=config,
    )

    if result.get("status") != "COMPLETED":

        raise RuntimeError(
            "Investigation subgraph did not complete"
        )

    # Explicit child-to-parent state mapping.

    return {
        "release": result["release"],
        "report": result["report"],
        "specialist_results": result[
            "specialist_results"
        ],
        "execution_history": result[
            "execution_history"
        ],
        "round_number": result["round_number"],
        "termination_reason": result[
            "termination_reason"
        ],
        "status": "INVESTIGATION_COMPLETED",
    }


def record_validation(
    state: WorkflowState,
) -> dict:

    history = list(
        state.get("validation_history", [])
    )

    history.append(
        state["validation_result"]
    )

    return {
        "validation_history": history,
    }


def route_validation(
    state: WorkflowState,
) -> str:

    settings = get_settings()

    result = state["validation_result"]

    if result.outcome == ValidationOutcome.VALID:

        return "complete"

    if result.outcome == ValidationOutcome.FATAL:

        return "escalate"

    attempts = state.get(
        "reassessment_attempts",
        0,
    )

    if attempts >= settings.max_reflection_attempts:

        return "escalate"

    if not result.affected_specialists:

        return "escalate"

    return "reassess"


def reassess_specialists(
    state: WorkflowState,
) -> dict:

    release = state["release"]

    validation = state["validation_result"]

    executions = dict(
        state["specialist_results"]
    )

    history = dict(
        state["execution_history"]
    )

    attempt = (
        state.get("reassessment_attempts", 0)
        + 1
    )

    round_number = (
        state.get("round_number", 0)
        + 1
    )

    for specialist in validation.affected_specialists:

        specialist_issues = [
            issue
            for issue in validation.issues
            if issue.specialist == specialist
        ]

        objective = (
            "Correct the following validation issues "
            "while preserving all valid policy findings:\n"
            + "\n".join(
                f"{issue.code}: {issue.message}"
                + (
                    f" Policy: {issue.policy_id}"
                    if issue.policy_id
                    else ""
                )
                for issue in specialist_issues
            )
        )

        task = InvestigationTask(
            specialist=specialist,
            objective=objective,
            reason=(
                "Deterministic validation identified "
                "correctable inconsistencies."
            ),
        )

        result = execute_worker(
            {
                "release": release,
                "task": task,
                "round_number": round_number,
                "previous_execution": executions[
                    specialist.value
                ],
            }
        )

        executions.update(
            result["specialist_results"]
        )

        history.update(
            result["execution_history"]
        )

    # Rebuild the consolidated report using
    # the latest specialist assessments.

    try:

        report = RiskAggregator().aggregate(
            release=release,
            executions=list(executions.values()),
        )

    except ValueError as exc:

        failure = ValidationResult(
            outcome=ValidationOutcome.FATAL,
            issues=[
                ValidationIssue(
                    code="REASSESSMENT_AGGREGATION_FAILED",
                    message=str(exc),
                    outcome=ValidationOutcome.FATAL,
                )
            ],
            affected_specialists=[],
        )

        return {
            "specialist_results": executions,
            "execution_history": history,
            "reassessment_attempts": attempt,
            "round_number": round_number,
            "validation_result": failure,
            "status": "REASSESSMENT_FAILED",
        }

    return {
        "report": report,
        "specialist_results": executions,
        "execution_history": history,
        "reassessment_attempts": attempt,
        "round_number": round_number,
        "status": "REASSESSMENT_COMPLETED",
    }


def route_reassessment(
    state: WorkflowState,
) -> str:

    if state["status"] == "REASSESSMENT_FAILED":

        return "record_failure"

    return "validate"


def complete_workflow(
    state: WorkflowState,
) -> dict:

    if (
        state["validation_result"].outcome
        != ValidationOutcome.VALID
    ):

        raise RuntimeError(
            "Cannot complete an invalid workflow"
        )

    return {
        "status": "COMPLETED",
        "validation_errors": [],
    }


def escalate_workflow(
    state: WorkflowState,
) -> dict:

    validation = state["validation_result"]

    errors = [
        f"{issue.code}: {issue.message}"
        for issue in validation.issues
    ]

    if validation.outcome == ValidationOutcome.CORRECTABLE:

        errors.append(
            "Correctable issues remain unresolved "
            "within the reassessment budget."
        )

    return {
        "status": "ESCALATED",
        "validation_errors": errors,
    }
