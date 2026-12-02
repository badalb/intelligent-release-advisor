from app.models.release_evidence import RiskLevel
from app.models.release_report import ReleaseReport
from app.policies.policy_engine import PolicyEngine
from app.agents.synthesis_agent import synthesize


def generate_report(state: dict) -> dict:

    if not state["policy_compliant"]:
        raise ValueError("Policy compliance required.")

    release = state["release"]

    reports = list(
        state["specialist_results"].values()
    )

    blockers = sorted(
        [
            finding
            for report in reports
            for finding in report.blockers
        ],
        key=lambda item: item.policy_id,
    )

    conditions = sorted(
        [
            finding
            for report in reports
            for finding in report.conditions
        ],
        key=lambda item: item.policy_id,
    )

    if any(
        item.risk_level == RiskLevel.CRITICAL
        for item in blockers
    ):
        risk = RiskLevel.CRITICAL

    elif blockers:
        risk = RiskLevel.HIGH

    elif conditions:
        risk = RiskLevel.MEDIUM

    else:
        risk = RiskLevel.LOW

    report = ReleaseReport(
        release_id=release.release_id,
        service_name=release.service_name,
        version=release.version,
        recommendation=(
            state["policy_evaluation"].decision
        ),
        risk_level=risk,
        executive_summary=synthesize(state),
        blockers=blockers,
        conditions=conditions,
        positive_findings=list(dict.fromkeys(
            finding
            for report in reports
            for finding in report.positive_findings
        )),
        required_actions=list(dict.fromkeys(
            item.recommended_action
            for item in blockers + conditions
        )),
        human_review_required=True,
    )

    return {"report": report}


def validate_report(state: dict) -> dict:

    release = state["release"]
    report = state["report"]

    expected = PolicyEngine().evaluate(release)

    errors = []

    if not state["policy_compliant"]:
        errors.append("Policy reconciliation failed.")

    if (
        report.release_id != release.release_id
        or report.service_name != release.service_name
        or report.version != release.version
    ):
        errors.append("Release identity mismatch.")

    if report.recommendation != expected.decision:
        errors.append("Decision mismatch.")

    for category in ["blockers", "conditions"]:

        actual = getattr(report, category)
        required = getattr(expected, category)

        actual_ids = [
            item.policy_id for item in actual
        ]

        expected_ids = [
            item.policy_id for item in required
        ]

        if sorted(actual_ids) != sorted(expected_ids):
            errors.append(f"{category} mismatch.")

        expected_evidence = {
            item.policy_id: item.evidence_id
            for item in required
        }

        for finding in actual:

            if set(finding.evidence_ids) != {
                expected_evidence.get(
                    finding.policy_id
                )
            }:
                errors.append(
                    f"Invalid evidence: "
                    f"{finding.policy_id}"
                )

    if not report.human_review_required:
        errors.append("Human review required.")

    return {
        "validation_passed": not errors,
        "enforcement_errors": errors,
        "status": (
            "ESCALATED" if errors else "COMPLETED"
        ),
        "report": None if errors else report,
    }


def finalize_safely(state: dict) -> dict:

    try:
        result = generate_report(state)

        return validate_report({
            **state,
            **result,
        })

    except Exception as exc:

        return {
            "status": "ESCALATED",
            "report": None,
            "validation_passed": False,
            "enforcement_errors": [
                f"{type(exc).__name__}: {exc}"
            ],
        }