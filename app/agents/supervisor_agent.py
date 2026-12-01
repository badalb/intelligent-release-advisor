
import json

from langchain_openai import ChatOpenAI

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from app.config import get_settings

from app.models.release_evidence import ReleaseEvidence

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.models.investigation_plan import (
    InvestigationPlan,
)

from app.prompts.supervisor_prompts import (
    SUPERVISOR_SYSTEM_PROMPT,
)

from app.policies.policy_catalog import POLICIES


class SupervisorAgent:

    def __init__(self):

        settings = get_settings()

        if not settings.openai_api_key:

            raise ValueError(
                "OPENAI_API_KEY is not configured"
            )

        model = ChatOpenAI(
            model=settings.openai_chat_model,
            api_key=settings.openai_api_key,
            temperature=0,
            timeout=60,
            max_retries=2,
        )

        self.model = model.with_structured_output(
            InvestigationPlan,
            method="json_schema",
            strict=True,
        )

    def plan(
        self,
        release: ReleaseEvidence,
        executions: dict[str, SpecialistExecution],
        round_number: int,
        max_rounds: int,
    ) -> InvestigationPlan:

        reports = {
            key: execution.report.model_dump(
                mode="json"
            )
            for key, execution in executions.items()
        }

        policies = [
            {
                "policy_id": policy.policy_id,
                "specialist": policy.specialist.value,
                "severity": policy.severity.value,
                "description": policy.description,
            }
            for policy in POLICIES
        ]

        context = {
            "release": release.model_dump(
                mode="json"
            ),
            "completed_assessments": reports,
            "policies": policies,
            "completed_rounds": round_number,
            "remaining_rounds": (
                max_rounds - round_number
            ),
        }

        messages = [
            SystemMessage(
                content=SUPERVISOR_SYSTEM_PROMPT
            ),
            HumanMessage(
                content=json.dumps(
                    context,
                    indent=2,
                )
            ),
        ]

        result = self.model.invoke(
            messages
        )

        return InvestigationPlan.model_validate(
            result
        )
