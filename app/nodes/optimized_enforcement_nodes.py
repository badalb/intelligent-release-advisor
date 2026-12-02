from time import time, perf_counter

from langchain_core.runnables import RunnableConfig

from app.config import get_settings
from app.models.release_evidence import RiskLevel
from app.models.agent_finding import SpecialistType
from app.models.specialist_execution import (
    SpecialistExecution,
)
from app.policies.policy_engine import PolicyEngine
from app.tools.release_tools import get_specialist_evidence
from app.agents.optimized_specialist_agent import (
    OptimizedSpecialistAgent,
)
from app.graphs.optimized_graph import (
    create_optimized_graph,
)


def investigate(state: dict) -> dict:

    result = create_optimized_graph().invoke({
        "release_id": state["release_id"],
        "specialist_results": {},
        "execution_history": {},
    })

    return {
        **result,
        "reflection_attempts": 0,
        "reconciliation_history": [],
        "enforcement_errors": [],
        "status": "INVESTIGATION_COMPLETED",
    }


def reconcile(state: dict) -> dict:

    release = state["release"]

    evaluation = PolicyEngine().evaluate(release)

    discrepancies = {}

    for specialist in SpecialistType:

        key = specialist.value

        report = state["specialist_results"].get(key)

        expected_blockers = {
            item.policy_id
            for item in evaluation.blockers
            if item.specialist == specialist
        }

        expected_conditions = {
            item.policy_id
            for item in evaluation.conditions
            if item.specialist == specialist
        }

        issues = []

        if report is None:

            discrepancies[key] = [
                "Missing specialist report."
            ]

            continue

        actual_blockers = [
            item.policy_id
            for item in report.blockers
        ]

        actual_conditions = [
            item.policy_id
            for item in report.conditions
        ]

        for category, expected, actual in [
            (
                "blockers",
                expected_blockers,
                actual_blockers,
            ),
            (
                "conditions",
                expected_conditions,
                actual_conditions,
            ),
        ]:

            missing = expected - set(actual)
            unexpected = set(actual) - expected

            if missing:
                issues.append(
                    f"Missing {category}: {sorted(missing)}"
                )

            if unexpected:
                issues.append(
                    f"Unexpected {category}: "
                    f"{sorted(unexpected)}"
                )

            if len(actual) != len(set(actual)):
                issues.append(
                    f"Duplicate {category}."
                )

        evidence = get_specialist_evidence(
            release,
            specialist,
        )

        if (
            report.release_id != release.release_id
            or report.specialist != specialist
        ):
            issues.append("Report identity mismatch.")

        for finding in (
            report.blockers + report.conditions
        ):

            if set(finding.evidence_ids) != {
                evidence.evidence_id
            }:
                issues.append(
                    f"Invalid evidence reference: "
                    f"{finding.policy_id}"
                )

        for finding in report.blockers:

            if finding.risk_level not in {
                RiskLevel.HIGH,
                RiskLevel.CRITICAL,
            }:
                issues.append(
                    f"Invalid blocker risk: "
                    f"{finding.policy_id}"
                )

        for finding in report.conditions:

            if finding.risk_level != RiskLevel.MEDIUM:
                issues.append(
                    f"Invalid condition risk: "
                    f"{finding.policy_id}"
                )

        if issues:
            discrepancies[key] = issues

    expected_keys = {
        specialist.value
        for specialist in SpecialistType
    }

    unexpected_keys = (
        set(state["specialist_results"])
        - expected_keys
    )

    history = [
        *state["reconciliation_history"],
        {
            "attempt": state["reflection_attempts"],
            "compliant": (
                not discrepancies
                and not unexpected_keys
            ),
            "discrepancies": discrepancies,
            "unexpected_specialists": sorted(
                unexpected_keys
            ),
        },
    ]

    return {
        "policy_evaluation": evaluation,
        "policy_compliant": (
            not discrepancies
            and not unexpected_keys
        ),
        "discrepancies": discrepancies,
        "unexpected_specialists": sorted(
            unexpected_keys
        ),
        "reconciliation_history": history,
    }


def route_reconciliation(state: dict) -> str:

    if state["policy_compliant"]:
        return "normalize"

    if state["unexpected_specialists"]:
        return "escalate"

    if (
        state["reflection_attempts"]
        >= get_settings().max_reflection_attempts
    ):
        return "escalate"

    return "reflect"


def reflect(
    state: dict,
    config: RunnableConfig,
) -> dict:

    reports = dict(state["specialist_results"])
    history = dict(state["execution_history"])

    attempt = state["reflection_attempts"] + 1

    release = state["release"]

    for key, issues in state["discrepancies"].items():

        specialist = SpecialistType(key)

        started_at = time()
        started = perf_counter()

        report = OptimizedSpecialistAgent().analyze(
            release=release,
            specialist=specialist,
            feedback="\n".join(issues),
            config={
                **config,
                "metadata": {
                    **config.get("metadata", {}),
                    "release_id": release.release_id,
                    "specialist": key,
                    "investigation_round": attempt + 1,
                    "workflow_version": "v4-optimized",
                },
            },
        )

        execution = SpecialistExecution(
            specialist=specialist,
            report=report,
            duration_seconds=round(
                perf_counter() - started, 3
            ),
            tool_calls=0,
            successful_tool_calls=0,
            started_at=started_at,
            completed_at=time(),
        )

        reports[key] = report

        history[f"{attempt + 1}:{key}"] = execution

    return {
        "specialist_results": reports,
        "execution_history": history,
        "reflection_attempts": attempt,
    }


def normalize_risks(state: dict) -> dict:

    if not state["policy_compliant"]:
        raise ValueError("Policy reconciliation failed.")

    reports = {}

    for key, report in state["specialist_results"].items():

        if any(
            item.risk_level == RiskLevel.CRITICAL
            for item in report.blockers
        ):
            risk = RiskLevel.CRITICAL

        elif report.blockers:
            risk = RiskLevel.HIGH

        elif report.conditions:
            risk = RiskLevel.MEDIUM

        else:
            risk = RiskLevel.LOW

        reports[key] = report.model_copy(
            update={"risk_level": risk}
        )

    return {
        "specialist_results": reports,
        "status": "READY_FOR_SYNTHESIS",
    }


def escalate(state: dict) -> dict:

    return {
        "status": "ESCALATED",
        "enforcement_errors": [
            "Unable to establish policy compliance."
        ],
    }