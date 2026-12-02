
from datetime import datetime, timezone
from uuid import uuid4

from langchain_core.runnables import (
    RunnableConfig,
)

from langgraph.types import interrupt

from app.graphs.enforced_graph import (
    create_enforced_graph,
)

from app.models.release_evidence import (
    ReleaseDecision,
)

from app.models.validation_result import (
    ValidationOutcome,
)

from app.models.approval import (
    ApprovalAction,
    ApprovalStatus,
    ApprovalRequest,
    ApprovalDecision,
    ApprovalRecord,
)

from app.state.approval_state import (
    ApprovalState,
)

from app.policies.policy_engine import (
    PolicyEngine,
)


def utc_now() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


def run_enforced_investigation(
    state: ApprovalState,
    config: RunnableConfig,
) -> dict:

    graph = create_enforced_graph()

    initial_state = {
        "release_id": state["release_id"],
        "reassessment_attempts": 0,
        "reflection_attempts": 0,
        "validation_history": [],
        "reconciliation_history": [],
        "normalization_history": [],
        "enforcement_errors": [],
    }

    result = graph.invoke(
        initial_state,
        config=config,
    )

    return {
        **result,
        "approval_status": (
            ApprovalStatus.NOT_STARTED
        ),
        "approval_errors": [],
    }


def eligibility_errors(
    state: ApprovalState,
) -> list[str]:

    errors = []

    if state.get("status") != "COMPLETED":

        errors.append(
            "Investigation did not complete."
        )

        return errors

    report = state.get("report")

    release = state.get("release")

    evaluation = state.get(
        "policy_evaluation"
    )

    reconciliation = state.get(
        "reconciliation"
    )

    validation = state.get(
        "validation_result"
    )

    if (
        report is None
        or release is None
        or evaluation is None
        or reconciliation is None
        or validation is None
    ):

        return [
            "Required investigation state is missing."
        ]

    if validation.outcome != (
        ValidationOutcome.VALID
    ):

        errors.append(
            "Final report validation failed."
        )

    if not reconciliation.compliant:

        errors.append(
            "Policy reconciliation is noncompliant."
        )

    # Reevaluate the persisted evidence using
    # the authoritative deterministic engine.

    fresh_evaluation = PolicyEngine().evaluate(
        release
    )

    if fresh_evaluation != evaluation:

        errors.append(
            "Persisted policy evaluation does not "
            "match current executable policies."
        )

    if (
        report.recommendation
        != fresh_evaluation.decision
    ):

        errors.append(
            "Report recommendation does not match "
            "the deterministic decision."
        )

    if (
        report.release_id != release.release_id
        or report.service_name != release.service_name
        or report.version != release.version
    ):

        errors.append(
            "Release report identity mismatch."
        )

    expected_blockers = {
        item.policy_id
        for item in fresh_evaluation.blockers
    }

    expected_conditions = {
        item.policy_id
        for item in fresh_evaluation.conditions
    }

    actual_blockers = {
        item.policy_id
        for item in report.blockers
    }

    actual_conditions = {
        item.policy_id
        for item in report.conditions
    }

    if expected_blockers != actual_blockers:

        errors.append(
            "Report blocker set does not match "
            "the policy engine."
        )

    if expected_conditions != actual_conditions:

        errors.append(
            "Report condition set does not match "
            "the policy engine."
        )

    return errors


def check_approval_eligibility(
    state: ApprovalState,
) -> dict:

    errors = eligibility_errors(state)

    if errors:

        return {
            "approval_status": (
                ApprovalStatus.ESCALATED
            ),
            "approval_errors": errors,
        }

    report = state["report"]

    evaluation = state["policy_evaluation"]

    if (
        evaluation.blockers
        or report.blockers
        or report.recommendation
        == ReleaseDecision.NO_GO
    ):

        return {
            "approval_status": (
                ApprovalStatus.BLOCKED
            ),
            "approval_errors": [
                "Mandatory release blockers "
                "cannot be overridden."
            ],
        }

    return {
        "approval_status": (
            ApprovalStatus.NOT_STARTED
        ),
        "approval_errors": [],
    }


def route_approval_eligibility(
    state: ApprovalState,
) -> str:

    if state["approval_status"] in {
        ApprovalStatus.BLOCKED,
        ApprovalStatus.ESCALATED,
    }:

        return "blocked"

    return "prepare"


def prepare_approval_request(
    state: ApprovalState,
) -> dict:

    report = state["report"]

    request = ApprovalRequest(
        approval_id=uuid4().hex,
        release_id=report.release_id,
        service_name=report.service_name,
        version=report.version,
        recommendation=report.recommendation,
        risk_level=report.risk_level,
        executive_summary=(
            report.executive_summary
        ),
        blocker_ids=sorted(
            finding.policy_id
            for finding in report.blockers
        ),
        condition_ids=sorted(
            finding.policy_id
            for finding in report.conditions
        ),
        required_actions=(
            report.required_actions
        ),
        requested_at=utc_now(),
    )

    return {
        "approval_request": request,
        "approval_status": (
            ApprovalStatus.AWAITING_APPROVAL
        ),
    }


def await_human_approval(
    state: ApprovalState,
) -> dict:

    request = state["approval_request"]

    # No external side effects before interrupt.
    # This node will restart when resumed.

    response = interrupt({
        "type": "RELEASE_APPROVAL",
        "request": request.model_dump(
            mode="json"
        ),
        "allowed_actions": [
            "APPROVE",
            "REJECT",
        ],
    })

    decision = ApprovalDecision.model_validate(
        response
    )

    return {
        "approval_decision": decision,
    }


def validate_human_decision(
    request: ApprovalRequest,
    decision: ApprovalDecision,
) -> list[str]:

    errors = []

    if (
        request.approval_id
        != decision.approval_id
    ):

        errors.append(
            "Approval request ID mismatch."
        )

    if request.blocker_ids:

        errors.append(
            "Mandatory blockers cannot "
            "be overridden."
        )

    if request.recommendation == (
        ReleaseDecision.NO_GO
    ):

        errors.append(
            "NO_GO releases cannot be approved."
        )

    expected = set(
        request.condition_ids
    )

    acknowledged = set(
        decision.acknowledged_conditions
    )

    unexpected = acknowledged - expected

    if unexpected:

        errors.append(
            "Unknown acknowledged conditions: "
            f"{sorted(unexpected)}"
        )

    if decision.action == (
        ApprovalAction.APPROVE
    ):

        missing = expected - acknowledged

        if missing:

            errors.append(
                "All outstanding conditions "
                "must be acknowledged: "
                f"{sorted(missing)}"
            )

    return errors


def finalize_approval(
    state: ApprovalState,
) -> dict:

    request = state["approval_request"]

    decision = state["approval_decision"]

    report = state["report"]

    # Defense in depth: repeat the eligibility
    # checks after the human decision arrives.

    errors = eligibility_errors(state)

    errors.extend(
        validate_human_decision(
            request,
            decision,
        )
    )

    if report.blockers:

        errors.append(
            "Mandatory blockers are present."
        )

    if (
        request.release_id != report.release_id
        or request.service_name != report.service_name
        or request.version != report.version
        or request.recommendation
        != report.recommendation
        or set(request.condition_ids)
        != {
            item.policy_id
            for item in report.conditions
        }
    ):

        errors.append(
            "Approval request no longer matches "
            "the validated report."
        )

    if errors:

        final_status = ApprovalStatus.ESCALATED

        reason = "; ".join(errors)

    elif decision.action == (
        ApprovalAction.REJECT
    ):

        final_status = ApprovalStatus.REJECTED

        reason = (
            "Release rejected by reviewer."
        )

    elif report.recommendation == (
        ReleaseDecision.CONDITIONAL_GO
    ):

        final_status = (
            ApprovalStatus.CONDITIONALLY_APPROVED
        )

        reason = (
            "Reviewer acknowledged all "
            "outstanding conditional policies. "
            "Conditions remain unresolved "
            "unless independently verified."
        )

    else:

        final_status = ApprovalStatus.APPROVED

        reason = (
            "Release approved by reviewer."
        )

    record = ApprovalRecord(
        approval_id=request.approval_id,
        release_id=report.release_id,
        service_name=report.service_name,
        version=report.version,
        original_recommendation=(
            report.recommendation
        ),
        final_status=final_status,
        decision=decision,
        reason=reason,
        recorded_at=utc_now(),
    )

    return {
        "approval_status": final_status,
        "approval_record": record,
        "approval_errors": errors,
    }


def finalize_blocked_release(
    state: ApprovalState,
) -> dict:

    status = state["approval_status"]

    report = state.get("report")

    errors = state.get(
        "approval_errors",
        [],
    )

    if report is None or (
        state.get("status") != "COMPLETED"
    ):

        return {
            "approval_status": status,
        }

    record = ApprovalRecord(
        approval_id=uuid4().hex,
        release_id=report.release_id,
        service_name=report.service_name,
        version=report.version,
        original_recommendation=(
            report.recommendation
        ),
        final_status=status,
        decision=None,
        reason="; ".join(errors),
        recorded_at=utc_now(),
    )

    return {
        "approval_record": record,
    }
