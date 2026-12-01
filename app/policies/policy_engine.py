
from collections.abc import Callable

from app.models.release_evidence import (
    ReleaseEvidence,
    ReleaseDecision,
)

from app.models.policy_evaluation import (
    PolicyMatch,
    PolicyEvaluation,
)

from app.policies.policy_catalog import (
    POLICIES,
    PolicySeverity,
)

from app.tools.release_tools import (
    get_specialist_evidence,
)


POLICY_PREDICATES: dict[
    str,
    Callable[[ReleaseEvidence], bool],
] = {

    # CODE POLICIES

    "CODE-001": lambda r: (
        r.code.breaking_api_changes is True
        and r.code.api_compatibility_verified is not True
    ),

    "CODE-002": lambda r: (
        r.code.kafka_schema_compatible is False
    ),

    "CODE-003": lambda r: (
        r.code.breaking_api_changes is None
        or r.code.kafka_schema_compatible is None
    ),

    # QUALITY POLICIES

    "QA-001": lambda r: (
        r.quality.unit_tests_failed > 0
    ),

    "QA-002": lambda r: (
        r.quality.integration_tests_failed > 0
    ),

    "QA-003": lambda r: (
        not r.quality.test_execution_completed
    ),

    "QA-004": lambda r: (
        r.quality.performance_regression_percent
        is not None
        and
        r.quality.performance_regression_percent > 20
    ),

    "QA-005": lambda r: (
        r.quality.test_coverage_percent is None
        or r.quality.test_coverage_percent < 80
    ),

    "QA-006": lambda r: (
        r.quality.performance_regression_percent
        is None
        or
        10 < r.quality.performance_regression_percent <= 20
    ),

    # SECURITY POLICIES

    "SEC-001": lambda r: (
        r.security.critical_vulnerabilities > 0
    ),

    "SEC-002": lambda r: (
        r.security.secrets_detected is True
    ),

    "SEC-003": lambda r: (
        not r.security.scan_completed
    ),

    "SEC-004": lambda r: (
        r.security.high_vulnerabilities > 0
    ),

    "SEC-005": lambda r: (
        r.security.secrets_detected is None
    ),

    # INFRASTRUCTURE POLICIES

    "INFRA-001": lambda r: (
        r.infrastructure.database_migration_required
        and
        r.infrastructure.migration_backward_compatible
        is not True
    ),

    "INFRA-002": lambda r: (
        r.infrastructure.database_migration_required
        and
        r.infrastructure.migration_tested
        is not True
    ),

    "INFRA-003": lambda r: (
        r.infrastructure.capacity_verified
        is not True
    ),

    "INFRA-004": lambda r: (
        r.infrastructure.dependency_health_verified
        is not True
    ),

    # ROLLBACK POLICIES

    "RB-001": lambda r: (
        r.rollback.rollback_plan_available
        is not True
    ),

    "RB-002": lambda r: (
        r.rollback.rollback_tested
        is not True
    ),

    "RB-003": lambda r: (
        r.rollback.backup_verified
        is not True
    ),

    "RB-004": lambda r: (
        r.rollback.estimated_recovery_minutes is None
        or
        r.rollback.estimated_recovery_minutes > 30
    ),
}


class PolicyEngine:

    def __init__(self):

        self.validate_catalog()

    def validate_catalog(self) -> None:

        catalog_ids = [
            policy.policy_id
            for policy in POLICIES
        ]

        if len(catalog_ids) != len(set(catalog_ids)):

            raise ValueError(
                "Duplicate policy IDs in catalog"
            )

        expected = set(catalog_ids)

        actual = set(POLICY_PREDICATES)

        if expected != actual:

            raise ValueError(
                "Policy catalog and predicates differ. "
                f"Missing predicates: {expected - actual}. "
                f"Unexpected predicates: {actual - expected}"
            )

    def evaluate(
        self,
        release: ReleaseEvidence,
    ) -> PolicyEvaluation:

        blockers = []

        conditions = []

        for policy in POLICIES:

            predicate = POLICY_PREDICATES[
                policy.policy_id
            ]

            if not predicate(release):

                continue

            evidence = get_specialist_evidence(
                release,
                policy.specialist,
            )

            match = PolicyMatch(
                policy_id=policy.policy_id,
                specialist=policy.specialist,
                severity=policy.severity,
                description=policy.description,
                evidence_id=evidence.evidence_id,
            )

            if policy.severity == PolicySeverity.BLOCKER:

                blockers.append(match)

            else:

                conditions.append(match)

        blockers.sort(
            key=lambda match: match.policy_id
        )

        conditions.sort(
            key=lambda match: match.policy_id
        )

        if blockers:

            decision = ReleaseDecision.NO_GO

        elif conditions:

            decision = ReleaseDecision.CONDITIONAL_GO

        else:

            decision = ReleaseDecision.GO

        return PolicyEvaluation(
            release_id=release.release_id,
            evaluated_policy_count=len(POLICIES),
            blockers=blockers,
            conditions=conditions,
            decision=decision,
        )
