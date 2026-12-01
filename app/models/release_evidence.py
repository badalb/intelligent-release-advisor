
from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator,
)


class DeploymentEnvironment(str, Enum):

    STAGING = "STAGING"
    PRODUCTION = "PRODUCTION"


class ReleaseDecision(str, Enum):

    GO = "GO"
    CONDITIONAL_GO = "CONDITIONAL_GO"
    NO_GO = "NO_GO"


class RiskLevel(str, Enum):

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EvidenceModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    evidence_id: str


class CodeEvidence(EvidenceModel):

    changed_files: int = Field(ge=0)

    affected_services: list[str]

    breaking_api_changes: bool | None

    api_compatibility_verified: bool | None

    kafka_schema_compatible: bool | None


class QualityEvidence(EvidenceModel):

    unit_tests_passed: int = Field(ge=0)
    unit_tests_failed: int = Field(ge=0)

    integration_tests_passed: int = Field(ge=0)
    integration_tests_failed: int = Field(ge=0)

    test_coverage_percent: float | None = Field(
        ge=0,
        le=100,
    )

    performance_regression_percent: float | None

    test_execution_completed: bool


class SecurityEvidence(EvidenceModel):

    critical_vulnerabilities: int = Field(ge=0)
    high_vulnerabilities: int = Field(ge=0)
    medium_vulnerabilities: int = Field(ge=0)

    scan_completed: bool

    secrets_detected: bool | None


class InfrastructureEvidence(EvidenceModel):

    capacity_verified: bool | None

    dependency_health_verified: bool | None

    database_migration_required: bool

    migration_backward_compatible: bool | None

    migration_tested: bool | None


class RollbackEvidence(EvidenceModel):

    rollback_plan_available: bool | None

    rollback_tested: bool | None

    backup_verified: bool | None

    estimated_recovery_minutes: int | None = Field(
        ge=0,
    )


class ReleaseEvidence(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    release_id: str

    service_name: str

    version: str

    environment: DeploymentEnvironment

    release_description: str

    code: CodeEvidence

    quality: QualityEvidence

    security: SecurityEvidence

    infrastructure: InfrastructureEvidence

    rollback: RollbackEvidence

    @model_validator(mode="after")
    def validate_evidence_ids(self):

        evidence_ids = [
            self.code.evidence_id,
            self.quality.evidence_id,
            self.security.evidence_id,
            self.infrastructure.evidence_id,
            self.rollback.evidence_id,
        ]

        if len(set(evidence_ids)) != len(evidence_ids):

            raise ValueError(
                "Evidence IDs must be unique "
                "within a release"
            )

        return self

    def get_evidence_ids(self) -> set[str]:

        return {
            self.code.evidence_id,
            self.quality.evidence_id,
            self.security.evidence_id,
            self.infrastructure.evidence_id,
            self.rollback.evidence_id,
        }
