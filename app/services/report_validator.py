
from app.models.agent_finding import SpecialistType

from app.models.release_evidence import (
    ReleaseEvidence,
    ReleaseDecision,
    RiskLevel,
)

from app.models.release_report import ReleaseReport

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.validation_result import (
    ValidationIssue,
    ValidationOutcome,
)

from app.policies.policy_catalog import (
    get_specialist_policies,
    PolicySeverity,
)

from app.tools.release_tools import (
    get_specialist_evidence,
)

from app.services.risk_aggregator import (
    RiskAggregator,
)


class ReportValidator:

    def validate_structure(
        self,
        release: ReleaseEvidence,
        report: ReleaseReport,
        executions: dict[str, SpecialistExecution],
    ) -> list[ValidationIssue]:

        issues = []

        def fatal(code, message):

            issues.append(
                ValidationIssue(
                    code=code,
                    message=message,
                    outcome=ValidationOutcome.FATAL,
                )
            )

        if report.release_id != release.release_id:

            fatal(
                "RELEASE_ID_MISMATCH",
                "Report release ID does not match evidence.",
            )

        if report.service_name != release.service_name:

            fatal(
                "SERVICE_NAME_MISMATCH",
                "Report service name does not match evidence.",
            )

        if report.version != release.version:

            fatal(
                "VERSION_MISMATCH",
                "Report version does not match evidence.",
            )

        expected = {
            specialist.value
            for specialist in SpecialistType
        }

        actual = set(executions)

        if actual != expected:

            fatal(
                "INVALID_SPECIALIST_COVERAGE",
                f"Missing: {sorted(expected - actual)}; "
                f"Unexpected: {sorted(actual - expected)}",
            )

        for key, execution in executions.items():

            if key != execution.specialist.value:

                fatal(
                    "SPECIALIST_KEY_MISMATCH",
                    f"Invalid specialist result key: {key}",
                )

            if execution.report.release_id != release.release_id:

                fatal(
                    "SPECIALIST_RELEASE_MISMATCH",
                    f"{key} assessed a different release.",
                )

            if execution.report.specialist != execution.specialist:

                fatal(
                    "SPECIALIST_IDENTITY_MISMATCH",
                    f"{key} returned an incorrect identity.",
                )

            if execution.successful_tool_calls < 2:

                fatal(
                    "INCOMPLETE_TOOL_EXECUTION",
                    f"{key} did not complete required tool calls.",
                )

        return issues

    def validate_consistency(
        self,
        release: ReleaseEvidence,
        report: ReleaseReport,
        executions: dict[str, SpecialistExecution],
    ) -> list[ValidationIssue]:

        issues = []

        for execution in executions.values():

            specialist = execution.specialist

            assessment = execution.report

            policies = {
                policy.policy_id: policy
                for policy in get_specialist_policies(
                    specialist
                )
            }

            evidence = get_specialist_evidence(
                release,
                specialist,
            )

            seen = set()

            def correctable(
                code,
                message,
                policy_id=None,
            ):

                issues.append(
                    ValidationIssue(
                        code=code,
                        message=message,
                        outcome=(
                            ValidationOutcome.CORRECTABLE
                        ),
                        specialist=specialist,
                        policy_id=policy_id,
                    )
                )

            for findings, severity in [
                (
                    assessment.blockers,
                    PolicySeverity.BLOCKER,
                ),
                (
                    assessment.conditions,
                    PolicySeverity.CONDITIONAL,
                ),
            ]:

                for finding in findings:

                    policy = policies.get(
                        finding.policy_id
                    )

                    if policy is None:

                        correctable(
                            "INVALID_POLICY",
                            "Policy is unknown or outside "
                            "the specialist scope.",
                            finding.policy_id,
                        )

                    elif policy.severity != severity:

                        correctable(
                            "INVALID_POLICY_SEVERITY",
                            "Policy classification does "
                            "not match the catalog.",
                            finding.policy_id,
                        )

                    if finding.policy_id in seen:

                        correctable(
                            "DUPLICATE_POLICY",
                            "Policy appears more than once.",
                            finding.policy_id,
                        )

                    seen.add(finding.policy_id)

                    if set(finding.evidence_ids) != {
                        evidence.evidence_id
                    }:

                        correctable(
                            "INVALID_EVIDENCE_REFERENCE",
                            "Finding references incorrect "
                            "or missing evidence.",
                            finding.policy_id,
                        )

                    allowed_risks = (
                        {
                            RiskLevel.HIGH,
                            RiskLevel.CRITICAL,
                        }
                        if severity == PolicySeverity.BLOCKER
                        else {RiskLevel.MEDIUM}
                    )

                    if finding.risk_level not in allowed_risks:

                        correctable(
                            "INVALID_FINDING_RISK",
                            "Finding risk level conflicts "
                            "with its policy classification.",
                            finding.policy_id,
                        )

            if assessment.blockers:

                expected_risk = (
                    RiskLevel.CRITICAL
                    if any(
                        finding.risk_level == RiskLevel.CRITICAL
                        for finding in assessment.blockers
                    )
                    else RiskLevel.HIGH
                )

            elif assessment.conditions:

                expected_risk = RiskLevel.MEDIUM

            else:

                expected_risk = RiskLevel.LOW

            if assessment.risk_level != expected_risk:

                correctable(
                    "SPECIALIST_RISK_MISMATCH",
                    f"Expected risk {expected_risk.value}, "
                    f"received {assessment.risk_level.value}.",
                )

        # Validate consolidated report against
        # the deterministic aggregation contract.

        try:

            expected_report = RiskAggregator().aggregate(
                release=release,
                executions=list(executions.values()),
            )

        except ValueError as exc:

            if not issues:

                issues.append(
                    ValidationIssue(
                        code="AGGREGATION_VALIDATION_FAILED",
                        message=str(exc),
                        outcome=ValidationOutcome.FATAL,
                    )
                )

            return issues

        if report != expected_report:

            issues.append(
                ValidationIssue(
                    code="AGGREGATED_REPORT_MISMATCH",
                    message=(
                        "Consolidated report differs from "
                        "the deterministic aggregation "
                        "of current specialist assessments."
                    ),
                    outcome=ValidationOutcome.FATAL,
                )
            )

        return issues
