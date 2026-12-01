
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from langgraph.prebuilt import (
    ToolNode,
    tools_condition,
)

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.models.agent_finding import (
    SpecialistType,
)

from app.agents.specialist_agent import (
    SpecialistAgent,
)

from app.state.specialist_state import (
    SpecialistState,
)


def create_specialist_graph(
    release: ReleaseEvidence,
    specialist: SpecialistType,
):

    agent = SpecialistAgent(
        release=release,
        specialist=specialist,
    )

    builder = StateGraph(
        SpecialistState
    )

    builder.add_node(
        "call_model",
        agent.call_model,
    )

    builder.add_node(
        "tools",
        ToolNode(agent.tools),
    )

    builder.add_node(
        "generate_report",
        agent.generate_report,
    )

    builder.add_edge(
        START,
        "call_model",
    )

    builder.add_conditional_edges(
        "call_model",
        tools_condition,
        {
            "tools": "tools",
            END: "generate_report",
        },
    )

    builder.add_edge(
        "tools",
        "call_model",
    )

    builder.add_edge(
        "generate_report",
        END,
    )

    return builder.compile()
