
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.release_state import (
    ReleaseState,
)

from app.nodes.baseline_nodes import (
    load_evidence,
    analyze_release,
    finalize_report,
)


def create_baseline_graph():

    builder = StateGraph(
        ReleaseState
    )

    # Register nodes

    builder.add_node(
        "load_evidence",
        load_evidence,
    )

    builder.add_node(
        "analyze_release",
        analyze_release,
    )

    builder.add_node(
        "finalize_report",
        finalize_report,
    )

    # Define execution flow

    builder.add_edge(
        START,
        "load_evidence",
    )

    builder.add_edge(
        "load_evidence",
        "analyze_release",
    )

    builder.add_edge(
        "analyze_release",
        "finalize_report",
    )

    builder.add_edge(
        "finalize_report",
        END,
    )

    # Compile executable graph

    return builder.compile()
