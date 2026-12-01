
from langchain_openai import ChatOpenAI

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from app.config import get_settings

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.release_report import (
    ReleaseReport,
)

from app.prompts.baseline_prompts import (
    BASELINE_SYSTEM_PROMPT,
)


class BaselineAgent:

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

        self.structured_model = (
            model.with_structured_output(
                ReleaseReport,
                method="json_schema",
                strict=True,
            )
        )

    def analyze(
        self,
        release: ReleaseEvidence,
    ) -> ReleaseReport:

        messages = [

            SystemMessage(
                content=BASELINE_SYSTEM_PROMPT
            ),

            HumanMessage(
                content=(
                    "Analyze the following release "
                    "evidence:\n\n"
                    + release.model_dump_json(
                        indent=2
                    )
                )
            ),
        ]

        report = self.structured_model.invoke(
            messages
        )

        return ReleaseReport.model_validate(
            report
        )
