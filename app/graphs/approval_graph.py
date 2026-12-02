
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.approval_state import (
    ApprovalState,
)

from app.nodes.approval_nodes import (
    run_enforced_investigation,
    check_approval_eligibility,
    route_approval_eligibility,
    prepare_approval_request,
    await_human_approval,
    finalize_approval,
    finalize_blocked_release,
)


def create_approval_graph(
    checkpointer=None,
    store=None,
):

    builder = StateGraph(
        ApprovalState
    )

    builder.add_node(
        "investigation",
        run_enforced_investigation,
    )

    builder.add_node(
        "check_eligibility",
        check_approval_eligibility,
    )

    builder.add_node(
        "prepare_approval",
        prepare_approval_request,
    )

    builder.add_node(
        "await_approval",
        await_human_approval,
    )

    builder.add_node(
        "finalize_approval",
        finalize_approval,
    )

    builder.add_node(
        "finalize_blocked",
        finalize_blocked_release,
    )

    builder.add_edge(
        START,
        "investigation",
    )

    builder.add_edge(
        "investigation",
        "check_eligibility",
    )

    builder.add_conditional_edges(
        "check_eligibility",
        route_approval_eligibility,
        {
            "prepare": "prepare_approval",
            "blocked": "finalize_blocked",
        },
    )

    builder.add_edge(
        "prepare_approval",
        "await_approval",
    )

    builder.add_edge(
        "await_approval",
        "finalize_approval",
    )

    builder.add_edge(
        "finalize_approval",
        END,
    )

    builder.add_edge(
        "finalize_blocked",
        END,
    )

    return builder.compile(
        checkpointer=checkpointer,
        store=store,
    )
