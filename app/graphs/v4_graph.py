from typing import NotRequired

from langgraph.graph import StateGraph, START, END
from langchain_core.runnables import RunnableConfig

from app.models.release_report import ReleaseReport

from app.graphs.optimized_enforced_graph import (
    OptimizedEnforcedState,
    create_optimized_enforced_graph,
)

from app.nodes.optimized_final_nodes import (
    finalize_safely,
)


class V4State(OptimizedEnforcedState):

    report: NotRequired[ReleaseReport | None]

    validation_passed: NotRequired[bool]


def investigate(
    state: V4State,
    config: RunnableConfig,
) -> dict:

    try:
        return create_optimized_enforced_graph().invoke(
            {"release_id": state["release_id"]},
            config=config,
        )

    except Exception as exc:

        return {
            "status": "ESCALATED",
            "policy_compliant": False,
            "validation_passed": False,
            "report": None,
            "enforcement_errors": [
                f"{type(exc).__name__}: {exc}"
            ],
        }


def route(state: V4State) -> str:

    if (
        state.get("status") == "READY_FOR_SYNTHESIS"
        and state.get("policy_compliant")
    ):
        return "finalize"

    return "escalate"


def escalate(state: V4State) -> dict:

    return {
        "status": "ESCALATED",
        "report": None,
        "validation_passed": False,
    }


def create_v4_graph():

    graph = StateGraph(V4State)

    graph.add_node("investigate", investigate)
    graph.add_node("finalize", finalize_safely)
    graph.add_node("escalate", escalate)

    graph.add_edge(START, "investigate")

    graph.add_conditional_edges(
        "investigate",
        route,
        {
            "finalize": "finalize",
            "escalate": "escalate",
        },
    )

    graph.add_edge("finalize", END)
    graph.add_edge("escalate", END)

    return graph.compile()