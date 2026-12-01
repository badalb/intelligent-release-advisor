
from app.models.agent_finding import SpecialistType

from app.models.validation_result import (
    ValidationOutcome,
    ValidationResult,
)

from app.state.validation_state import ValidationState

from app.services.report_validator import ReportValidator


def validate_structure(
    state: ValidationState,
) -> dict:

    validator = ReportValidator()

    issues = validator.validate_structure(
        release=state["release"],
        report=state["report"],
        executions=state["specialist_results"],
    )

    return {
        "structure_issues": issues,
    }


def route_structure_validation(
    state: ValidationState,
) -> str:

    if state["structure_issues"]:

        return "classify"

    return "consistency"


def validate_consistency(
    state: ValidationState,
) -> dict:

    validator = ReportValidator()

    issues = validator.validate_consistency(
        release=state["release"],
        report=state["report"],
        executions=state["specialist_results"],
    )

    return {
        "consistency_issues": issues,
    }


def classify_validation(
    state: ValidationState,
) -> dict:

    issues = (
        state.get("structure_issues", [])
        + state.get("consistency_issues", [])
    )

    if any(
        issue.outcome == ValidationOutcome.FATAL
        for issue in issues
    ):

        outcome = ValidationOutcome.FATAL

    elif issues:

        outcome = ValidationOutcome.CORRECTABLE

    else:

        outcome = ValidationOutcome.VALID

    affected = {
        issue.specialist
        for issue in issues
        if issue.specialist is not None
    }

    affected_specialists = [
        specialist
        for specialist in SpecialistType
        if specialist in affected
    ]

    result = ValidationResult(
        outcome=outcome,
        issues=issues,
        affected_specialists=affected_specialists,
    )

    return {
        "validation_result": result,
    }
