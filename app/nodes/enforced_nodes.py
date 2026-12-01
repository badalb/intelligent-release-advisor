
from langchain_core.runnables import RunnableConfig

from app.config import get_settings

from app.models.investigation_plan import (
    InvestigationTask,
)

from app.models.validation_result import (
    ValidationOutcome,
)

from app.state.enforced_state import EnforcedState

from app.policies.policy_engine import PolicyEngine

from app.services.policy_reconciler import (
    PolicyReconciler,
)

from app.services.risk_aggregator import (
    RiskAggregator,
)

from app.nodes.workflow_nodes import investigate

from app.nodes.supervisor_nodes import execute_worker


def investigate_safely(
    state: EnforcedState,
    config: RunnableConfig,
) -> dict:

    try:

        return investigate(
            state,
            config,
        )

    except Exception as exc:

        return {
            "status": "INVESTIGATION_FAILED",
            "enforcement_errors": [
                f"{type(exc).__name__}: {exc}"
            ],
        }


def route_investigation(
    state: EnforcedState,
) -> str:

    if state["status"] == "INVESTIGATION_FAILED":

        return "escalate"

    return "evaluate"


def evaluate_policies(
    state: EnforcedState,
) -> dict:

    try:

        evaluation = PolicyEngine().evaluate(
            state["release"]
        )

        return {
            "policy_evaluation": evaluation,
            "status": "POLICIES_EVALUATED",
        }

    except Exception as exc:

        return {
            "status": "POLICY_EVALUATION_FAILED",
            "enforcement_errors": [
                f"{type(exc).__name__}: {exc}"
            ],
        }


def route_policy_evaluation(
    state: EnforcedState,
) -> str:

    if state["status"] == "POLICY_EVALUATION_FAILED":

        return "escalate"

    return "normalize"


def normalize_risks(
    state: EnforcedState,
) -> dict:

    reconciler = PolicyReconciler()

    executions, corrections = (
        reconciler.normalize_risks(
            state["specialist_results"]
        )
    )

    history = list(
        state.get("normalization_history", [])
    )

    history.extend(corrections)

    return {
        "specialist_results": executions,
        "normalization_history": history,
        "status": "RISKS_NORMALIZED",
    }


def reconcile_policies(
    state: EnforcedState,
) -> dict:

    try:

        reconciliation = PolicyReconciler().reconcile(
            evaluation=state["policy_evaluation"],
            executions=state["specialist_results"],
        )

    except ValueError as exc:

        return {
            "status": "RECONCILIATION_FAILED",
            "enforcement_errors": [str(exc)],
        }

    history = list(
        state.get("reconciliation_history", [])
    )

    history.append(reconciliation)

    return {
        "reconciliation": reconciliation,
        "reconciliation_history": history,
        "status": "POLICIES_RECONCILED",
    }


def route_reconciliation(
    state: EnforcedState,
) -> str:

    if state["status"] == "RECONCILIATION_FAILED":

        return "escalate"

    reconciliation = state["reconciliation"]

    if reconciliation.compliant:

        return "aggregate"

    attempts = state.get(
        "reflection_attempts",
        0,
    )

    if attempts >= get_settings().max_reflection_attempts:

        return "escalate"

    if not reconciliation.affected_specialists:

        return "escalate"

    return "reflect"


def reflect_specialists(
    state: EnforcedState,
) -> dict:

    release = state["release"]

    reconciliation = state["reconciliation"]

    evaluation = state["policy_evaluation"]

    executions = dict(
        state["specialist_results"]
    )

    history = dict(
        state["execution_history"]
    )

    attempt = (
        state.get("reflection_attempts", 0)
        + 1
    )

    round_number = (
        state.get("round_number", 0)
        + 1
    )

    try:

        for specialist in (
            reconciliation.affected_specialists
        ):

            discrepancies = [
                item
                for item in reconciliation.discrepancies
                if item.specialist == specialist
            ]

            expected_matches = [
                match
                for match in (
                    evaluation.blockers
                    + evaluation.conditions
                )
                if match.specialist == specialist
            ]

            feedback = "\n".join(
                item.message
                for item in discrepancies
            )

            expected_policies = "\n".join(
                f"{match.policy_id} "
                f"[{match.severity.value}]: "
                f"{match.description}"
                for match in expected_matches
            ) or "No applicable policies."

            objective = (
                "Reassess the original release evidence "
                "and correct the policy discrepancies.\n\n"
                f"Evaluator feedback:\n{feedback}\n\n"
                "The deterministic policy engine "
                "identified these applicable policies:\n"
                f"{expected_policies}\n\n"
                "Return a complete specialist report, "
                "not merely the changed findings. "
                "Preserve all applicable policies, "
                "use accurate evidence references, "
                "and provide grounded remediation actions."
            )

            task = InvestigationTask(
                specialist=specialist,
                objective=objective,
                reason=(
                    "Independent policy evaluation "
                    "identified discrepancies."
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

    except Exception as exc:

        return {
            "specialist_results": executions,
            "execution_history": history,
            "reflection_attempts": attempt,
            "round_number": round_number,
            "status": "REFLECTION_FAILED",
            "enforcement_errors": [
                f"{type(exc).__name__}: {exc}"
            ],
        }

    return {
        "specialist_results": executions,
        "execution_history": history,
        "reflection_attempts": attempt,
        "round_number": round_number,
        "status": "REFLECTION_COMPLETED",
    }


def route_reflection(
    state: EnforcedState,
) -> str:

    if state["status"] == "REFLECTION_FAILED":

        return "escalate"

    return "normalize"


def aggregate_enforced_report(
    state: EnforcedState,
) -> dict:

    if not state["reconciliation"].compliant:

        return {
            "status": "AGGREGATION_FAILED",
            "enforcement_errors": [
                "Cannot aggregate noncompliant findings"
            ],
        }

    try:

        report = RiskAggregator().aggregate(
            release=state["release"],
            executions=list(
                state["specialist_results"].values()
            ),
        )

    except ValueError as exc:

        return {
            "status": "AGGREGATION_FAILED",
            "enforcement_errors": [str(exc)],
        }

    evaluation = state["policy_evaluation"]

    if report.recommendation != evaluation.decision:

        return {
            "status": "AGGREGATION_FAILED",
            "enforcement_errors": [
                "Aggregated recommendation conflicts "
                "with deterministic policy decision"
            ],
        }

    return {
        "report": report,
        "status": "ENFORCED_REPORT_AGGREGATED",
    }


def route_aggregation(
    state: EnforcedState,
) -> str:

    if state["status"] == "AGGREGATION_FAILED":

        return "escalate"

    return "validate"


def route_final_validation(
    state: EnforcedState,
) -> str:

    if (
        state["validation_result"].outcome
        == ValidationOutcome.VALID
    ):

        return "complete"

    return "escalate"


def complete_enforced_workflow(
    state: EnforcedState,
) -> dict:

    if not state["reconciliation"].compliant:

        raise RuntimeError(
            "Policy reconciliation is incomplete"
        )

    if (
        state["validation_result"].outcome
        != ValidationOutcome.VALID
    ):

        raise RuntimeError(
            "Final structural validation failed"
        )

    if (
        state["report"].recommendation
        != state["policy_evaluation"].decision
    ):

        raise RuntimeError(
            "Deterministic decision mismatch"
        )

    return {
        "status": "COMPLETED",
        "validation_errors": [],
        "enforcement_errors": [],
    }


def escalate_enforced_workflow(
    state: EnforcedState,
) -> dict:

    errors = list(
        state.get("enforcement_errors", [])
    )

    reconciliation = state.get("reconciliation")

    if reconciliation and not reconciliation.compliant:

        errors.extend(
            item.message
            for item in reconciliation.discrepancies
        )

    validation = state.get("validation_result")

    if validation:

        errors.extend(
            f"{issue.code}: {issue.message}"
            for issue in validation.issues
        )

    if not errors:

        errors.append(
            "Policy enforcement could not complete safely"
        )

    return {
        "status": "ESCALATED",
        "enforcement_errors": list(
            dict.fromkeys(errors)
        ),
        "validation_errors": list(
            dict.fromkeys(errors)
        ),
    }
