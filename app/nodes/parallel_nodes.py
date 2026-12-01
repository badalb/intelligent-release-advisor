
import time

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage,
)

from app.config import get_settings

from app.models.agent_finding import (
    SpecialistType,
)

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.state.parallel_state import (
    ParallelReleaseState,
)

from app.graphs.specialist_graph import (
    create_specialist_graph,
)

from app.services.risk_aggregator import (
    RiskAggregator,
)


def create_specialist_node(
    specialist: SpecialistType,
):

    def execute_specialist(
        state: ParallelReleaseState,
    ) -> dict:

        settings = get_settings()

        release = state["release"]

        started_at = time.perf_counter()

        graph = create_specialist_graph(
            release,
            specialist,
        )

        question = (
            f"Investigate release {release.release_id}, "
            f"service {release.service_name}, "
            f"version {release.version}. "
            f"Environment: {release.environment.value}. "
            "Retrieve your assigned evidence and policies "
            "and perform a complete assessment."
        )

        result = graph.invoke(
            {
                "messages": [
                    HumanMessage(
                        content=question
                    )
                ]
            },
            config={
                "recursion_limit": (
                    settings.max_graph_steps
                ),
                "run_name": (
                    f"{specialist.value.lower()}_specialist"
                ),
                "metadata": {
                    "release_id": release.release_id,
                    "specialist": specialist.value,
                    "workflow_version": "v2",
                },
                "tags": [
                    "release-advisor",
                    "parallel",
                    specialist.value.lower(),
                ],
            },
        )

        completed_at = time.perf_counter()

        tool_calls = 0

        successful_tool_calls = 0

        successful_tool_names = set()

        for message in result["messages"]:

            if isinstance(message, AIMessage):

                tool_calls += len(
                    message.tool_calls
                )

            elif isinstance(message, ToolMessage):

                if message.status == "success":

                    successful_tool_calls += 1

                    successful_tool_names.add(
                        message.name
                    )

        required_tools = {
            "get_release_evidence",
            "get_release_policies",
        }

        if not required_tools.issubset(
            successful_tool_names
        ):

            raise ValueError(
                f"{specialist.value}: "
                "Required evidence or policy tool "
                "was not executed successfully"
            )

        execution = SpecialistExecution(
            specialist=specialist,
            report=result["report"],
            duration_seconds=(
                completed_at - started_at
            ),
            tool_calls=tool_calls,
            successful_tool_calls=(
                successful_tool_calls
            ),
            started_at=started_at,
            completed_at=completed_at,
        )

        return {
            "specialist_executions": [
                execution
            ]
        }

    return execute_specialist


def aggregate_findings(
    state: ParallelReleaseState,
) -> dict:

    aggregator = RiskAggregator()

    report = aggregator.aggregate(
        release=state["release"],
        executions=state[
            "specialist_executions"
        ],
    )

    return {
        "report": report,
        "status": "AGGREGATION_COMPLETED",
    }
