
from app.models.release_evidence import (
    ReleaseEvidence,
    ReleaseDecision,
    RiskLevel,
)

from app.models.release_report import (
    ReleaseReport,
    ReleaseFinding,
)

from app.models.agent_finding import (
    SpecialistType,
)

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.policies.policy_catalog import (
    get_specialist_policies,
    PolicySeverity,
)

from app.tools.release_tools import (
    get_specialist_evidence,
)


class RiskAggregator:

    def validate_executions(
        self,
        release: ReleaseEvidence,
        executions: list[SpecialistExecution],
    ) -> None:

        expected = set(SpecialistType)

        actual = {
            execution.specialist
            for execution in executions
        }

        if actual != expected:

            missing = expected - actual

            raise ValueError(
                f"Missing specialists: {missing}"
            )

        if len(executions) != len(expected):

            raise ValueError(
                "Duplicate specialist executions"
            )

        for execution in executions:

            report = execution.report

            specialist = execution.specialist

            if report.release_id != release.release_id:

                raise ValueError(
                    "Specialist release ID mismatch"
                )

            if report.specialist != specialist:

                raise ValueError(
                    "Specialist identity mismatch"
                )

            if execution.successful_tool_calls < 2:

                raise ValueError(
                    f"{specialist.value}: "
                    "Insufficient successful tool calls"
                )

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

                    policy = policies.get(
                        finding.policy_id
                    )

                    if policy is None:

                        raise ValueError(
                            f"{specialist.value}: "
                            f"Unknown or out-of-scope policy "
                            f"{finding.policy_id}"
                        )

                    if policy.severity != severity:

                        raise ValueError(
                            f"Incorrect policy classification: "
                            f"{finding.policy_id}"
                        )

                    if finding.policy_id in seen:

                        raise ValueError(
                            f"Duplicate policy: "
                            f"{finding.policy_id}"
                        )

                    seen.add(finding.policy_id)

                    if (
                        not finding.evidence_ids
                        or set(finding.evidence_ids)
                        != {evidence.evidence_id}
                    ):

                        raise ValueError(
                            f"Invalid evidence references: "
                            f"{finding.policy_id}"
                        )

    def determine_decision(
        self,
        blockers: list[ReleaseFinding],
        conditions: list[ReleaseFinding],
    ) -> tuple[ReleaseDecision, RiskLevel]:

        if blockers:

            risk_level = (
                RiskLevel.CRITICAL
                if any(
                    finding.risk_level
                    == RiskLevel.CRITICAL
                    for finding in blockers
                )
                else RiskLevel.HIGH
            )

            return (
                ReleaseDecision.NO_GO,
                risk_level,
            )

        if conditions:

            return (
                ReleaseDecision.CONDITIONAL_GO,
                RiskLevel.MEDIUM,
            )

        return (
            ReleaseDecision.GO,
            RiskLevel.LOW,
        )

    def build_summary(
        self,
        release: ReleaseEvidence,
        decision: ReleaseDecision,
        blockers: list[ReleaseFinding],
        conditions: list[ReleaseFinding],
    ) -> str:

        summary = (
            f"Release {release.release_id} for "
            f"{release.service_name} version "
            f"{release.version} was assessed by "
            f"five specialist agents. "
            f"The investigation identified "
            f"{len(blockers)} mandatory blockers "
            f"and {len(conditions)} conditional risks. "
        )

        if decision == ReleaseDecision.NO_GO:

            summary += (
                "The release should not proceed "
                "until mandatory blockers are resolved. "
            )

        elif decision == ReleaseDecision.CONDITIONAL_GO:

            summary += (
                "The release requires resolution or "
                "authorized acceptance of conditional "
                "risks before proceeding. "
            )

        else:

            summary += (
                "No applicable blockers or conditional "
                "risks were reported by the specialists. "
            )

        if blockers:

            summary += (
                "Mandatory blockers: "
                + "; ".join(
                    f"{finding.policy_id}: {finding.title}"
                    for finding in blockers
                )
                + ". "
            )

        if conditions:

            summary += (
                "Conditional risks: "
                + "; ".join(
                    f"{finding.policy_id}: {finding.title}"
                    for finding in conditions
                )
                + ". "
            )

        summary += "Human review remains required."

        return summary

    def aggregate(
        self,
        release: ReleaseEvidence,
        executions: list[SpecialistExecution],
    ) -> ReleaseReport:

        self.validate_executions(
            release,
            executions,
        )

        specialist_order = {
            specialist: index
            for index, specialist
            in enumerate(SpecialistType)
        }

        ordered = sorted(
            executions,
            key=lambda execution: specialist_order[
                execution.specialist
            ],
        )

        blockers = []

        conditions = []

        positive_findings = []

        for execution in ordered:

            report = execution.report

            blockers.extend(report.blockers)

            conditions.extend(report.conditions)

            positive_findings.extend(
                f"[{report.specialist.value}] {finding}"
                for finding in report.positive_findings
            )

        blockers.sort(
            key=lambda finding: finding.policy_id
        )

        conditions.sort(
            key=lambda finding: finding.policy_id
        )

        decision, risk_level = (
            self.determine_decision(
                blockers,
                conditions,
            )
        )

        required_actions = list(
            dict.fromkeys(
                finding.recommended_action
                for finding in blockers + conditions
            )
        )

        return ReleaseReport(
            release_id=release.release_id,
            service_name=release.service_name,
            version=release.version,
            recommendation=decision,
            risk_level=risk_level,
            executive_summary=self.build_summary(
                release,
                decision,
                blockers,
                conditions,
            ),
            blockers=blockers,
            conditions=conditions,
            positive_findings=positive_findings,
            required_actions=required_actions,
            human_review_required=True,
        )
