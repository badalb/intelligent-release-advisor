from langgraph.graph import StateGraph, START, END

from app.state.optimized_state import OptimizedState

from app.nodes.optimized_nodes import (
    load_evidence,
    dispatch_specialists,
    execute_specialist,
    verify_specialist_coverage,
)


def create_optimized_graph():

    graph = StateGraph(OptimizedState)

    graph.add_node(
        "load_evidence",
        load_evidence,
    )

    graph.add_node(
        "specialist_worker",
        execute_specialist,
    )

    graph.add_node(
        "verify_coverage",
        verify_specialist_coverage,
    )

    graph.add_edge(START, "load_evidence")

    graph.add_conditional_edges(
        "load_evidence",
        dispatch_specialists,
        ["specialist_worker"],
    )

    graph.add_edge(
        "specialist_worker",
        "verify_coverage",
    )

    graph.add_edge("verify_coverage", END)

    return graph.compile()