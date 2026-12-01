
from typing import (
    Annotated,
    TypedDict,
    NotRequired,
)

from langchain_core.messages import AnyMessage

from langgraph.graph.message import add_messages

from app.models.agent_finding import (
    SpecialistReport,
)


class SpecialistState(TypedDict):

    messages: Annotated[
        list[AnyMessage],
        add_messages,
    ]

    report: NotRequired[SpecialistReport]
