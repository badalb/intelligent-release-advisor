
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.models.agent_finding import (
    SpecialistType,
)

from app.state.parallel_state import (
    ParallelReleaseState,
)

from app.nodes.baseline_nodes import (
    load_evidence,
    finalize_report,
)

from app.nodes.parallel_nodes import (
    create_specialist_node,
    aggregate_findings,
)


def create_parallel_graph():

    builder = StateGraph(
        ParallelReleaseState
    )

    builder.add_node(
        "load_evidence",
        load_evidence,
    )

    builder.add_node(
        "aggregate_findings",
        aggregate_findings,
    )

    builder.add_node(
        "finalize_report",
        finalize_report,
    )

    specialist_nodes = []

    for specialist in SpecialistType:

        node_name = (
            f"{specialist.value.lower()}_agent"
        )

        builder.add_node(
            node_name,
            create_specialist_node(
                specialist
            ),
        )

        specialist_nodes.append(
            node_name
        )

    # Entry point

    builder.add_edge(
        START,
        "load_evidence",
    )

    # Fan-out

    for node_name in specialist_nodes:

        builder.add_edge(
            "load_evidence",
            node_name,
        )

    # Fan-in synchronization barrier

    builder.add_edge(
        specialist_nodes,
        "aggregate_findings",
    )

    # Finalization

    builder.add_edge(
        "aggregate_findings",
        "finalize_report",
    )

    builder.add_edge(
        "finalize_report",
        END,
    )

    return builder.compile()
