
from langchain_core.tools import tool

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.agent_finding import (
    SpecialistType,
)

from app.policies.policy_catalog import (
    format_specialist_policies,
)


EVIDENCE_ATTRIBUTES = {
    SpecialistType.CODE: "code",
    SpecialistType.QUALITY: "quality",
    SpecialistType.SECURITY: "security",
    SpecialistType.INFRASTRUCTURE: "infrastructure",
    SpecialistType.ROLLBACK: "rollback",
}


def get_specialist_evidence(
    release: ReleaseEvidence,
    specialist: SpecialistType,
):

    attribute = EVIDENCE_ATTRIBUTES[specialist]

    return getattr(release, attribute)


def create_specialist_tools(
    release: ReleaseEvidence,
    specialist: SpecialistType,
):

    @tool
    def get_release_evidence() -> str:
        """
        Retrieve the release evidence assigned to
        this specialist, including its evidence ID.

        Use this tool before analyzing release risks.
        """

        evidence = get_specialist_evidence(
            release,
            specialist,
        )

        return evidence.model_dump_json(
            indent=2
        )

    @tool
    def get_release_policies() -> str:
        """
        Retrieve the mandatory blocker policies
        and conditional risk policies assigned
        to this specialist.

        Evaluate every returned policy.
        """

        return format_specialist_policies(
            specialist
        )

    return [
        get_release_evidence,
        get_release_policies,
    ]
