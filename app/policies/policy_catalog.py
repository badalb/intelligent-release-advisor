
from dataclasses import dataclass
from enum import Enum

from app.models.agent_finding import SpecialistType


class PolicySeverity(str, Enum):

    BLOCKER = "BLOCKER"
    CONDITIONAL = "CONDITIONAL"


@dataclass(frozen=True)
class ReleasePolicy:

    policy_id: str
    specialist: SpecialistType
    severity: PolicySeverity
    description: str


B = PolicySeverity.BLOCKER
C = PolicySeverity.CONDITIONAL

S = SpecialistType


POLICIES = [

    # Code impact policies

    ReleasePolicy(
        "CODE-001",
        S.CODE,
        B,
        "Breaking API changes exist and API "
        "compatibility is not confirmed.",
    ),

    ReleasePolicy(
        "CODE-002",
        S.CODE,
        B,
        "Kafka schema compatibility is false.",
    ),

    ReleasePolicy(
        "CODE-003",
        S.CODE,
        C,
        "Breaking API change status or Kafka "
        "schema compatibility is unknown.",
    ),

    # Quality policies

    ReleasePolicy(
        "QA-001",
        S.QUALITY,
        B,
        "Unit test failures greater than zero.",
    ),

    ReleasePolicy(
        "QA-002",
        S.QUALITY,
        B,
        "Integration test failures greater than zero.",
    ),

    ReleasePolicy(
        "QA-003",
        S.QUALITY,
        B,
        "Test execution is incomplete.",
    ),

    ReleasePolicy(
        "QA-004",
        S.QUALITY,
        B,
        "Performance regression greater than 20%.",
    ),

    ReleasePolicy(
        "QA-005",
        S.QUALITY,
        C,
        "Test coverage below 80% or unknown.",
    ),

    ReleasePolicy(
        "QA-006",
        S.QUALITY,
        C,
        "Performance regression greater than 10% "
        "and at most 20%, or unknown.",
    ),

    # Security policies

    ReleasePolicy(
        "SEC-001",
        S.SECURITY,
        B,
        "Critical vulnerabilities greater than zero.",
    ),

    ReleasePolicy(
        "SEC-002",
        S.SECURITY,
        B,
        "Exposed secrets detected.",
    ),

    ReleasePolicy(
        "SEC-003",
        S.SECURITY,
        B,
        "Security scan incomplete.",
    ),

    ReleasePolicy(
        "SEC-004",
        S.SECURITY,
        C,
        "High-severity vulnerabilities greater "
        "than zero.",
    ),

    ReleasePolicy(
        "SEC-005",
        S.SECURITY,
        C,
        "Secret detection status is unknown.",
    ),

    # Infrastructure policies

    ReleasePolicy(
        "INFRA-001",
        S.INFRASTRUCTURE,
        B,
        "Database migration is required and backward "
        "compatibility is not confirmed.",
    ),

    ReleasePolicy(
        "INFRA-002",
        S.INFRASTRUCTURE,
        B,
        "Database migration is required and migration "
        "testing is not confirmed.",
    ),

    ReleasePolicy(
        "INFRA-003",
        S.INFRASTRUCTURE,
        C,
        "Infrastructure capacity is not confirmed.",
    ),

    ReleasePolicy(
        "INFRA-004",
        S.INFRASTRUCTURE,
        C,
        "Dependency health is not confirmed.",
    ),

    # Rollback policies

    ReleasePolicy(
        "RB-001",
        S.ROLLBACK,
        B,
        "Rollback plan is unavailable or unknown.",
    ),

    ReleasePolicy(
        "RB-002",
        S.ROLLBACK,
        C,
        "Rollback testing is not confirmed.",
    ),

    ReleasePolicy(
        "RB-003",
        S.ROLLBACK,
        C,
        "Backup verification is not confirmed.",
    ),

    ReleasePolicy(
        "RB-004",
        S.ROLLBACK,
        C,
        "Estimated recovery time greater than "
        "30 minutes or unknown.",
    ),
]


def get_specialist_policies(
    specialist: SpecialistType,
) -> list[ReleasePolicy]:

    return [
        policy
        for policy in POLICIES
        if policy.specialist == specialist
    ]


def format_specialist_policies(
    specialist: SpecialistType,
) -> str:

    policies = get_specialist_policies(specialist)

    return "\n".join(
        f"{policy.policy_id} "
        f"[{policy.severity.value}]: "
        f"{policy.description}"
        for policy in policies
    )
