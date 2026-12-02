from typing import TypedDict, NotRequired

from langgraph.graph import StateGraph, START, END

from app.models.release_evidence import ReleaseEvidence
from app.models.agent_finding import SpecialistReport
from app.models.specialist_execution import (
    SpecialistExecution,
)
from app.models.policy_evaluation import PolicyEvaluation

from app.nodes.optimized_enforcement_nodes import (
    investigate,
    reconcile,
    route_reconciliation,
    reflect,
    normalize_risks,
    escalate,
)


class OptimizedEnforcedState(TypedDict):

    release_id: str

    release: NotRequired[ReleaseEvidence]

    specialist_results: NotRequired[
        dict[str, SpecialistReport]
    ]

    execution_history: NotRequired[
        dict[str, SpecialistExecution]
    ]

    policy_evaluation: NotRequired[PolicyEvaluation]

    policy_compliant: NotRequired[bool]

    discrepancies: NotRequired[
        dict[str, list[str]]
    ]

    unexpected_specialists: NotRequired[list[str]]

    reflection_attempts: NotRequired[int]

    reconciliation_history: NotRequired[list[dict]]

    enforcement_errors: NotRequired[list[str]]

    status: NotRequired[str]


def create_optimized_enforced_graph():

    graph = StateGraph(OptimizedEnforcedState)

    graph.add_node("investigate", investigate)
    graph.add_node("reconcile", reconcile)
    graph.add_node("reflect", reflect)
    graph.add_node("normalize", normalize_risks)
    graph.add_node("escalate", escalate)

    graph.add_edge(START, "investigate")

    graph.add_edge("investigate", "reconcile")

    graph.add_conditional_edges(
        "reconcile",
        route_reconciliation,
        {
            "normalize": "normalize",
            "reflect": "reflect",
            "escalate": "escalate",
        },
    )

    graph.add_edge("reflect", "reconcile")

    graph.add_edge("normalize", END)
    graph.add_edge("escalate", END)

    return graph.compile()