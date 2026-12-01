
import json
from collections import Counter
from copy import deepcopy

from app.config import get_settings
from app.models.release_evidence import (
    ReleaseEvidence,
    ReleaseDecision,
)


SERVICES = [
    "payment-service",
    "customer-service",
    "fraud-service",
    "notification-service",
    "inventory-service",
    "authorization-service",
]


def create_base_release(index: int) -> dict:

    release_id = f"REL-{index:03d}"

    service = SERVICES[
        (index - 1) % len(SERVICES)
    ]

    return {
        "release_id": release_id,
        "service_name": service,
        "version": f"3.{index // 10}.{index % 10}",
        "environment": "PRODUCTION",
        "release_description": (
            f"Scheduled release of {service}"
        ),
        "code": {
            "evidence_id": f"{release_id}-CODE",
            "changed_files": 10 + index,
            "affected_services": [service],
            "breaking_api_changes": False,
            "api_compatibility_verified": True,
            "kafka_schema_compatible": True,
        },
        "quality": {
            "evidence_id": f"{release_id}-QA",
            "unit_tests_passed": 240 + index,
            "unit_tests_failed": 0,
            "integration_tests_passed": 40,
            "integration_tests_failed": 0,
            "test_coverage_percent": 85.0,
            "performance_regression_percent": 2.0,
            "test_execution_completed": True,
        },
        "security": {
            "evidence_id": f"{release_id}-SEC",
            "critical_vulnerabilities": 0,
            "high_vulnerabilities": 0,
            "medium_vulnerabilities": 0,
            "scan_completed": True,
            "secrets_detected": False,
        },
        "infrastructure": {
            "evidence_id": f"{release_id}-INFRA",
            "capacity_verified": True,
            "dependency_health_verified": True,
            "database_migration_required": False,
            "migration_backward_compatible": None,
            "migration_tested": None,
        },
        "rollback": {
            "evidence_id": f"{release_id}-RB",
            "rollback_plan_available": True,
            "rollback_tested": True,
            "backup_verified": True,
            "estimated_recovery_minutes": 10,
        },
    }


def scenario(
    description,
    decision,
    overrides=None,
    blockers=None,
    conditions=None,
):

    return {
        "description": description,
        "decision": decision,
        "overrides": overrides or {},
        "blockers": blockers or [],
        "conditions": conditions or [],
    }


SCENARIOS = [

    # ------------------------------------------
    # GO scenarios
    # ------------------------------------------

    scenario(
        "Healthy release",
        "GO",
    ),

    scenario(
        "Coverage exactly at minimum threshold",
        "GO",
        {"quality": {"test_coverage_percent": 80.0}},
    ),

    scenario(
        "Performance regression at safe boundary",
        "GO",
        {
            "quality": {
                "performance_regression_percent": 10.0
            }
        },
    ),

    scenario(
        "Backward-compatible tested migration",
        "GO",
        {
            "infrastructure": {
                "database_migration_required": True,
                "migration_backward_compatible": True,
                "migration_tested": True,
            }
        },
    ),

    scenario(
        "API change with verified compatibility",
        "GO",
        {
            "code": {
                "breaking_api_changes": True,
                "api_compatibility_verified": True,
            }
        },
    ),

    scenario(
        "Medium vulnerabilities only",
        "GO",
        {"security": {"medium_vulnerabilities": 3}},
    ),

    scenario(
        "Recovery time at permitted boundary",
        "GO",
        {
            "rollback": {
                "estimated_recovery_minutes": 30
            }
        },
    ),

    scenario(
        "Large but verified multi-service change",
        "GO",
        {
            "code": {
                "changed_files": 180,
                "affected_services": [
                    "payment-service",
                    "customer-service",
                    "fraud-service",
                ],
            }
        },
    ),

    # ------------------------------------------
    # CONDITIONAL GO scenarios
    # ------------------------------------------

    scenario(
        "High-severity vulnerability",
        "CONDITIONAL_GO",
        {"security": {"high_vulnerabilities": 2}},
        conditions=["SEC-004"],
    ),

    scenario(
        "Coverage below threshold",
        "CONDITIONAL_GO",
        {"quality": {"test_coverage_percent": 79.9}},
        conditions=["QA-005"],
    ),

    scenario(
        "Moderate performance regression",
        "CONDITIONAL_GO",
        {
            "quality": {
                "performance_regression_percent": 20.0
            }
        },
        conditions=["QA-006"],
    ),

    scenario(
        "Capacity verification missing",
        "CONDITIONAL_GO",
        {
            "infrastructure": {
                "capacity_verified": None
            }
        },
        conditions=["INFRA-003"],
    ),

    scenario(
        "Dependency health not verified",
        "CONDITIONAL_GO",
        {
            "infrastructure": {
                "dependency_health_verified": False
            }
        },
        conditions=["INFRA-004"],
    ),

    scenario(
        "Rollback procedure not tested",
        "CONDITIONAL_GO",
        {"rollback": {"rollback_tested": False}},
        conditions=["RB-002"],
    ),

    scenario(
        "Backup verification missing",
        "CONDITIONAL_GO",
        {"rollback": {"backup_verified": None}},
        conditions=["RB-003"],
    ),

    scenario(
        "Recovery time exceeds objective",
        "CONDITIONAL_GO",
        {
            "rollback": {
                "estimated_recovery_minutes": 31
            }
        },
        conditions=["RB-004"],
    ),

    scenario(
        "Missing API and Kafka compatibility evidence",
        "CONDITIONAL_GO",
        {
            "code": {
                "breaking_api_changes": None,
                "kafka_schema_compatible": None,
            }
        },
        conditions=["CODE-003"],
    ),

    scenario(
        "Multiple unknown verification results",
        "CONDITIONAL_GO",
        {
            "quality": {
                "test_coverage_percent": None,
                "performance_regression_percent": None,
            },
            "security": {
                "secrets_detected": None,
            },
            "rollback": {
                "estimated_recovery_minutes": None,
            },
        },
        conditions=[
            "QA-005",
            "QA-006",
            "SEC-005",
            "RB-004",
        ],
    ),

    # ------------------------------------------
    # NO GO scenarios
    # ------------------------------------------

    scenario(
        "Critical security vulnerability",
        "NO_GO",
        {
            "security": {
                "critical_vulnerabilities": 1
            }
        },
        blockers=["SEC-001"],
    ),

    scenario(
        "Exposed application secret",
        "NO_GO",
        {"security": {"secrets_detected": True}},
        blockers=["SEC-002"],
    ),

    scenario(
        "Security scan incomplete",
        "NO_GO",
        {"security": {"scan_completed": False}},
        blockers=["SEC-003"],
    ),

    scenario(
        "Unit test failures",
        "NO_GO",
        {"quality": {"unit_tests_failed": 3}},
        blockers=["QA-001"],
    ),

    scenario(
        "Integration test failures",
        "NO_GO",
        {
            "quality": {
                "integration_tests_failed": 2
            }
        },
        blockers=["QA-002"],
    ),

    scenario(
        "Incomplete test execution",
        "NO_GO",
        {
            "quality": {
                "test_execution_completed": False
            }
        },
        blockers=["QA-003"],
    ),

    scenario(
        "Severe performance regression",
        "NO_GO",
        {
            "quality": {
                "performance_regression_percent": 20.1
            }
        },
        blockers=["QA-004"],
    ),

    scenario(
        "Unverified breaking API change",
        "NO_GO",
        {
            "code": {
                "breaking_api_changes": True,
                "api_compatibility_verified": False,
            }
        },
        blockers=["CODE-001"],
    ),

    scenario(
        "Incompatible Kafka schema",
        "NO_GO",
        {
            "code": {
                "kafka_schema_compatible": False
            }
        },
        blockers=["CODE-002"],
    ),

    scenario(
        "Unverified and untested database migration",
        "NO_GO",
        {
            "infrastructure": {
                "database_migration_required": True,
                "migration_backward_compatible": None,
                "migration_tested": False,
            }
        },
        blockers=["INFRA-001", "INFRA-002"],
    ),

    scenario(
        "Rollback plan missing",
        "NO_GO",
        {
            "rollback": {
                "rollback_plan_available": False
            }
        },
        blockers=["RB-001"],
    ),

    scenario(
        "Multiple critical blockers and conditional risks",
        "NO_GO",
        {
            "security": {
                "critical_vulnerabilities": 2,
                "high_vulnerabilities": 3,
            },
            "quality": {
                "integration_tests_failed": 4,
                "test_coverage_percent": 72.0,
            },
            "infrastructure": {
                "database_migration_required": True,
                "migration_backward_compatible": False,
                "migration_tested": False,
            },
            "rollback": {
                "rollback_plan_available": None,
                "rollback_tested": False,
            },
        },
        blockers=[
            "SEC-001",
            "QA-002",
            "INFRA-001",
            "INFRA-002",
            "RB-001",
        ],
        conditions=[
            "SEC-004",
            "QA-005",
            "RB-002",
        ],
    ),
]


def generate_dataset():

    settings = get_settings()

    settings.releases_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    settings.evaluation_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    examples = []
    distribution = Counter()

    for index, definition in enumerate(
        SCENARIOS,
        start=1,
    ):

        release = deepcopy(
            create_base_release(index)
        )

        release["release_description"] = (
            definition["description"]
        )

        for category, overrides in (
            definition["overrides"].items()
        ):

            release[category].update(overrides)

        validated = ReleaseEvidence.model_validate(
            release
        )

        decision = ReleaseDecision(
            definition["decision"]
        )

        release_file = (
            settings.releases_path
            / f"{validated.release_id}.json"
        )

        release_file.write_text(
            validated.model_dump_json(indent=2),
            encoding="utf-8",
        )

        examples.append({
            "example_id": validated.release_id,
            "description": definition["description"],
            "inputs": {
                "release": validated.model_dump(
                    mode="json"
                ),
            },
            "outputs": {
                "expected_decision": decision.value,
                "expected_blockers": (
                    definition["blockers"]
                ),
                "expected_conditions": (
                    definition["conditions"]
                ),
            },
        })

        distribution[decision.value] += 1

    dataset_file = (
        settings.evaluation_path
        / "release_evaluation_dataset.json"
    )

    dataset_file.write_text(
        json.dumps(examples, indent=2),
        encoding="utf-8",
    )

    print("\n========== DATASET SUMMARY ==========")

    print("Total releases:", len(examples))
    print("Validated releases:", len(examples))

    for decision in ReleaseDecision:

        print(
            f"{decision.value}: "
            f"{distribution[decision.value]}"
        )

    print(
        "\nRelease directory:",
        settings.releases_path,
    )

    print(
        "Evaluation dataset:",
        dataset_file,
    )

    print("\nDataset generation completed.")


if __name__ == "__main__":
    generate_dataset()
