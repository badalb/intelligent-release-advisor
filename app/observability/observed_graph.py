
from langchain_core.runnables import RunnableConfig

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.enforced_state import EnforcedState

from app.graphs.enforced_graph import (
    create_enforced_graph,
)

from app.observability.progress import (
    observe_node,
    emit_progress,
)


def create_observed_graph(
    fault: str = "none",
):

    enforced_graph = create_enforced_graph(
        fault=fault
    )

    def execute_investigation(
        state: EnforcedState,
        config: RunnableConfig,
    ) -> dict:

        emit_progress(
            node="enforced_workflow",
            event="INVESTIGATION_STARTED",
            release_id=state["release_id"],
            fault=fault,
        )

        result = enforced_graph.invoke(
            dict(state),
            config=config,
        )

        report = result.get("report")

        emit_progress(
            node="enforced_workflow",
            event="INVESTIGATION_FINISHED",
            status=result.get("status"),
            recommendation=(
                report.recommendation.value
                if report
                and result.get("status") == "COMPLETED"
                else "WITHHELD"
            ),
            reflection_attempts=result.get(
                "reflection_attempts",
                0,
            ),
            specialist_executions=len(
                result.get(
                    "execution_history",
                    {},
                )
            ),
        )

        return result

    builder = StateGraph(
        EnforcedState
    )

    builder.add_node(
        "observed_investigation",
        observe_node(
            "observed_investigation",
            execute_investigation,
        ),
    )

    builder.add_edge(
        START,
        "observed_investigation",
    )

    builder.add_edge(
        "observed_investigation",
        END,
    )

    return builder.compile()
