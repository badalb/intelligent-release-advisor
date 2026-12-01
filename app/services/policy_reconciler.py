
from app.models.agent_finding import SpecialistType

from app.models.release_evidence import RiskLevel

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.policy_evaluation import (
    PolicyEvaluation,
    PolicyDiscrepancy,
    DiscrepancyType,
    ReconciliationResult,
)

from app.policies.policy_catalog import (
    PolicySeverity,
)


class PolicyReconciler:

    def derive_risk(
        self,
        execution: SpecialistExecution,
    ) -> RiskLevel:

        report = execution.report

        if report.blockers:

            if any(
                finding.risk_level == RiskLevel.CRITICAL
                for finding in report.blockers
            ):

                return RiskLevel.CRITICAL

            return RiskLevel.HIGH

        if report.conditions:

            return RiskLevel.MEDIUM

        return RiskLevel.LOW

    def normalize_risks(
        self,
        executions: dict[str, SpecialistExecution],
    ) -> tuple[
        dict[str, SpecialistExecution],
        list[str],
    ]:

        normalized = {}

        corrections = []

        for key, execution in executions.items():

            expected_risk = self.derive_risk(
                execution
            )

            current_risk = execution.report.risk_level

            if current_risk != expected_risk:

                corrections.append(
                    f"{key}: "
                    f"{current_risk.value} -> "
                    f"{expected_risk.value}"
                )

                report = execution.report.model_copy(
                    update={
                        "risk_level": expected_risk,
                    }
                )

                execution = execution.model_copy(
                    update={
                        "report": report,
                    }
                )

            normalized[key] = execution

        return normalized, corrections

    def reconcile(
        self,
        evaluation: PolicyEvaluation,
        executions: dict[str, SpecialistExecution],
    ) -> ReconciliationResult:

        discrepancies = []

        expected_specialists = {
            specialist.value
            for specialist in SpecialistType
        }

        if set(executions) != expected_specialists:

            raise ValueError(
                "Incomplete or invalid specialist coverage"
            )

        for specialist in SpecialistType:

            execution = executions[specialist.value]

            report = execution.report

            if (
                execution.specialist != specialist
                or report.specialist != specialist
                or report.release_id != evaluation.release_id
            ):

                raise ValueError(
                    f"Invalid specialist identity: "
                    f"{specialist.value}"
                )

            expected = {
                match.policy_id: match
                for match in (
                    evaluation.blockers
                    + evaluation.conditions
                )
                if match.specialist == specialist
            }

            actual = {}

            for findings, severity in [
                (
                    report.blockers,
                    PolicySeverity.BLOCKER,
                ),
                (
                    report.conditions,
                    PolicySeverity.CONDITIONAL,
                ),
            ]:

                for finding in findings:

                    if finding.policy_id in actual:

                        raise ValueError(
                            "Duplicate reported policy: "
                            f"{finding.policy_id}"
                        )

                    actual[finding.policy_id] = severity

            expected_ids = set(expected)

            actual_ids = set(actual)

            for policy_id in sorted(
                expected_ids - actual_ids
            ):

                match = expected[policy_id]

                discrepancies.append(
                    PolicyDiscrepancy(
                        specialist=specialist,
                        policy_id=policy_id,
                        discrepancy_type=(
                            DiscrepancyType.MISSING_POLICY
                        ),
                        message=(
                            f"Missing applicable "
                            f"{match.severity.value} policy "
                            f"{policy_id}: "
                            f"{match.description}. "
                            f"Evidence: {match.evidence_id}"
                        ),
                    )
                )

            for policy_id in sorted(
                actual_ids - expected_ids
            ):

                discrepancies.append(
                    PolicyDiscrepancy(
                        specialist=specialist,
                        policy_id=policy_id,
                        discrepancy_type=(
                            DiscrepancyType.UNEXPECTED_POLICY
                        ),
                        message=(
                            f"Policy {policy_id} is not "
                            "applicable to the supplied "
                            "release evidence."
                        ),
                    )
                )

            for policy_id in sorted(
                expected_ids & actual_ids
            ):

                expected_severity = (
                    expected[policy_id].severity
                )

                actual_severity = actual[policy_id]

                if expected_severity != actual_severity:

                    discrepancies.append(
                        PolicyDiscrepancy(
                            specialist=specialist,
                            policy_id=policy_id,
                            discrepancy_type=(
                                DiscrepancyType.INCORRECT_SEVERITY
                            ),
                            message=(
                                f"Policy {policy_id} must be "
                                f"{expected_severity.value}, "
                                f"not {actual_severity.value}."
                            ),
                        )
                    )

        affected = {
            discrepancy.specialist
            for discrepancy in discrepancies
        }

        return ReconciliationResult(
            compliant=not discrepancies,
            discrepancies=discrepancies,
            affected_specialists=[
                specialist
                for specialist in SpecialistType
                if specialist in affected
            ],
        )
