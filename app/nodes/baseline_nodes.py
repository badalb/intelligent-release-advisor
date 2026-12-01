
import re

from app.config import get_settings

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.state.release_state import (
    ReleaseState,
)

from app.agents.baseline_agent import (
    BaselineAgent,
)


def load_evidence(
    state: ReleaseState,
) -> dict:

    settings = get_settings()

    release_id = state["release_id"]

    if not re.fullmatch(
        r"REL-\d{3}",
        release_id,
    ):

        raise ValueError(
            f"Invalid release ID: {release_id}"
        )

    release_file = (
        settings.releases_path
        / f"{release_id}.json"
    )

    if not release_file.is_file():

        raise FileNotFoundError(
            f"Release not found: {release_id}"
        )

    release = ReleaseEvidence.model_validate_json(
        release_file.read_text(
            encoding="utf-8"
        )
    )

    if release.release_id != release_id:

        raise ValueError(
            "Release ID does not match "
            "the requested release"
        )

    return {
        "release": release,
        "status": "EVIDENCE_LOADED",
    }


def analyze_release(
    state: ReleaseState,
) -> dict:

    release = state["release"]

    agent = BaselineAgent()

    report = agent.analyze(release)

    return {
        "report": report,
        "status": "ANALYSIS_COMPLETED",
    }


def finalize_report(
    state: ReleaseState,
) -> dict:

    release = state["release"]

    report = state["report"]

    errors = []

    valid_evidence_ids = (
        release.get_evidence_ids()
    )

    if report.release_id != release.release_id:

        errors.append(
            "Release ID mismatch"
        )

    if report.service_name != release.service_name:

        errors.append(
            "Service name mismatch"
        )

    if report.version != release.version:

        errors.append(
            "Release version mismatch"
        )

    findings = (
        report.blockers
        + report.conditions
    )

    for finding in findings:

        if not finding.evidence_ids:

            errors.append(
                f"{finding.policy_id}: "
                "Missing evidence references"
            )

        for evidence_id in finding.evidence_ids:

            if evidence_id not in valid_evidence_ids:

                errors.append(
                    f"{finding.policy_id}: "
                    f"Invalid evidence ID "
                    f"{evidence_id}"
                )

    return {
        "validation_errors": errors,
        "status": (
            "VALIDATION_FAILED"
            if errors
            else "COMPLETED"
        ),
    }
