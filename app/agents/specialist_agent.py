
from langchain_openai import ChatOpenAI

from langchain_core.messages import SystemMessage

from app.config import get_settings

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.agent_finding import (
    SpecialistType,
    SpecialistReport,
)

from app.prompts.specialist_prompts import (
    create_specialist_prompt,
    SPECIALIST_REPORT_PROMPT,
)

from app.tools.release_tools import (
    create_specialist_tools,
)

from app.state.specialist_state import (
    SpecialistState,
)


class SpecialistAgent:

    def __init__(
        self,
        release: ReleaseEvidence,
        specialist: SpecialistType,
    ):

        settings = get_settings()

        if not settings.openai_api_key:

            raise ValueError(
                "OPENAI_API_KEY is not configured"
            )

        self.release = release

        self.specialist = specialist

        self.system_prompt = (
            create_specialist_prompt(specialist)
        )

        self.tools = create_specialist_tools(
            release,
            specialist,
        )

        self.model = ChatOpenAI(
            model=settings.openai_chat_model,
            api_key=settings.openai_api_key,
            temperature=0,
            timeout=60,
            max_retries=2,
        )

        self.tool_model = self.model.bind_tools(
            self.tools
        )

        self.report_model = (
            self.model.with_structured_output(
                SpecialistReport,
                method="json_schema",
                strict=True,
            )
        )

    def call_model(
        self,
        state: SpecialistState,
    ) -> dict:

        messages = [

            SystemMessage(
                content=self.system_prompt
            ),

            *state["messages"],
        ]

        response = self.tool_model.invoke(
            messages
        )

        return {
            "messages": [response],
        }

    def generate_report(
        self,
        state: SpecialistState,
    ) -> dict:

        messages = [

            SystemMessage(
                content=(
                    self.system_prompt
                    + "\n\n"
                    + SPECIALIST_REPORT_PROMPT
                )
            ),

            *state["messages"],
        ]

        report = self.report_model.invoke(
            messages
        )

        return {
            "report": SpecialistReport.model_validate(
                report
            ),
        }
