
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.validation_state import ValidationState

from app.nodes.validation_nodes import (
    validate_structure,
    route_structure_validation,
    validate_consistency,
    classify_validation,
)


def create_validation_graph():

    builder = StateGraph(
        ValidationState
    )

    builder.add_node(
        "validate_structure",
        validate_structure,
    )

    builder.add_node(
        "validate_consistency",
        validate_consistency,
    )

    builder.add_node(
        "classify_validation",
        classify_validation,
    )

    builder.add_edge(
        START,
        "validate_structure",
    )

    builder.add_conditional_edges(
        "validate_structure",
        route_structure_validation,
        {
            "classify": "classify_validation",
            "consistency": "validate_consistency",
        },
    )

    builder.add_edge(
        "validate_consistency",
        "classify_validation",
    )

    builder.add_edge(
        "classify_validation",
        END,
    )

    return builder.compile()
