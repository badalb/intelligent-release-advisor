
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.workflow_state import WorkflowState

from app.graphs.validation_graph import (
    create_validation_graph,
)

from app.nodes.workflow_nodes import (
    investigate,
    record_validation,
    route_validation,
    reassess_specialists,
    route_reassessment,
    complete_workflow,
    escalate_workflow,
)


def create_workflow_graph():

    builder = StateGraph(
        WorkflowState
    )

    # Investigation uses an adapter node
    # with explicit state mapping.

    builder.add_node(
        "investigation",
        investigate,
    )

    # Validation is a compiled graph
    # registered directly as a node.

    builder.add_node(
        "validation",
        create_validation_graph(),
    )

    builder.add_node(
        "record_validation",
        record_validation,
    )

    builder.add_node(
        "reassess_specialists",
        reassess_specialists,
    )

    builder.add_node(
        "record_failure",
        record_validation,
    )

    builder.add_node(
        "complete_workflow",
        complete_workflow,
    )

    builder.add_node(
        "escalate_workflow",
        escalate_workflow,
    )

    builder.add_edge(
        START,
        "investigation",
    )

    builder.add_edge(
        "investigation",
        "validation",
    )

    builder.add_edge(
        "validation",
        "record_validation",
    )

    builder.add_conditional_edges(
        "record_validation",
        route_validation,
        {
            "complete": "complete_workflow",
            "reassess": "reassess_specialists",
            "escalate": "escalate_workflow",
        },
    )

    builder.add_conditional_edges(
        "reassess_specialists",
        route_reassessment,
        {
            "validate": "validation",
            "record_failure": "record_failure",
        },
    )

    builder.add_edge(
        "record_failure",
        "escalate_workflow",
    )

    builder.add_edge(
        "complete_workflow",
        END,
    )

    builder.add_edge(
        "escalate_workflow",
        END,
    )

    return builder.compile()
