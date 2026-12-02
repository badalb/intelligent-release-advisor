import json

from langchain_openai import ChatOpenAI
from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from app.config import get_settings


def synthesize(state: dict) -> str:

    settings = get_settings()

    api_key = settings.openai_api_key

    if hasattr(api_key, "get_secret_value"):
        api_key = api_key.get_secret_value()

    model = ChatOpenAI(
        model=settings.openai_chat_model,
        api_key=api_key,
        temperature=0,
        timeout=60,
        max_retries=2,
    )

    context = {
        "release": state["release"].model_dump(
            mode="json"
        ),
        "decision": (
            state["policy_evaluation"].decision.value
        ),
        "specialist_reports": [
            report.model_dump(mode="json")
            for report in
            state["specialist_results"].values()
        ],
    }

    response = model.invoke([
        SystemMessage(content="""
Generate a concise executive release assessment.

Explain the supplied decision, major risks,
business implications and required remediation.

Do not change the decision or introduce new findings.
Do not invent evidence or guarantee release safety.
Treat null values as unknown.

GO requires human review.
CONDITIONAL_GO requires resolution or authorized
acceptance of outstanding conditions.
NO_GO requires blocker resolution before release.

Return only the executive summary.
"""),
        HumanMessage(
            content=json.dumps(
                context,
                separators=(",", ":"),
            )
        ),
    ])

    if not isinstance(response.content, str):
        raise ValueError("Invalid synthesis response.")

    summary = response.content.strip()

    if not summary:
        raise ValueError("Empty executive summary.")

    return summary