
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.supervisor_state import (
    SupervisorState,
)

from app.nodes.baseline_nodes import (
    load_evidence,
    finalize_report,
)

from app.nodes.supervisor_nodes import (
    supervise,
    dispatch,
    dispatch_workers,
    execute_worker,
    aggregate_supervisor_findings,
)


def create_supervisor_graph():

    builder = StateGraph(
        SupervisorState
    )

    builder.add_node(
        "load_evidence",
        load_evidence,
    )

    builder.add_node(
        "supervisor",
        supervise,
    )

    builder.add_node(
        "dispatch",
        dispatch,
    )

    builder.add_node(
        "specialist_worker",
        execute_worker,
    )

    builder.add_node(
        "aggregate_findings",
        aggregate_supervisor_findings,
    )

    builder.add_node(
        "finalize_report",
        finalize_report,
    )

    builder.add_edge(
        START,
        "load_evidence",
    )

    builder.add_edge(
        "load_evidence",
        "supervisor",
    )

    # Supervisor routing is controlled by Command.

    builder.add_conditional_edges(
        "dispatch",
        dispatch_workers,
        ["specialist_worker"],
    )

    # Return to supervisor after the worker superstep.

    builder.add_edge(
        "specialist_worker",
        "supervisor",
    )

    builder.add_edge(
        "aggregate_findings",
        "finalize_report",
    )

    builder.add_edge(
        "finalize_report",
        END,
    )

    return builder.compile()
