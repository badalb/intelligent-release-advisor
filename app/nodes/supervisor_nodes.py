
import time

from typing import Literal

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage,
)

from langgraph.types import (
    Command,
    Send,
)

from app.config import get_settings

from app.agents.supervisor_agent import (
    SupervisorAgent,
)

from app.models.agent_finding import (
    SpecialistType,
)

from app.models.investigation_plan import (
    InvestigationTask,
    InvestigationPlan,
    SupervisorAction,
)

from app.models.specialist_execution import (
    SpecialistExecution,
)

from app.state.supervisor_state import (
    SupervisorState,
    WorkerState,
)

from app.graphs.specialist_graph import (
    create_specialist_graph,
)

from app.services.risk_aggregator import (
    RiskAggregator,
)


def supervise(
    state: SupervisorState,
) -> Command[
    Literal["dispatch", "aggregate_findings"]
]:

    settings = get_settings()

    release = state["release"]

    executions = state.get(
        "specialist_results",
        {},
    )

    round_number = state.get(
        "round_number",
        0,
    )

    missing = [
        specialist
        for specialist in SpecialistType
        if specialist.value not in executions
    ]

    # Enforce the delegation budget.

    if round_number >= settings.max_supervisor_rounds:

        if missing:

            raise ValueError(
                "Delegation budget exhausted before "
                "mandatory assessments completed"
            )

        return Command(
            update={
                "termination_reason": (
                    "MAX_ROUNDS_REACHED"
                ),
                "status": "INVESTIGATION_COMPLETED",
            },
            goto="aggregate_findings",
        )

    agent = SupervisorAgent()

    proposed_plan = agent.plan(
        release=release,
        executions=executions,
        round_number=round_number,
        max_rounds=settings.max_supervisor_rounds,
    )

    tasks_by_specialist = {}

    # Deduplicate proposed specialist tasks.

    if proposed_plan.action == SupervisorAction.DELEGATE:

        for task in proposed_plan.tasks:

            key = task.specialist.value

            if key not in tasks_by_specialist:

                tasks_by_specialist[key] = task

    # Mandatory coverage cannot be skipped.

    for specialist in missing:

        if specialist.value not in tasks_by_specialist:

            tasks_by_specialist[specialist.value] = (
                InvestigationTask(
                    specialist=specialist,
                    objective=(
                        "Perform a complete assessment "
                        "of all assigned evidence "
                        "and applicable policies."
                    ),
                    reason=(
                        "Mandatory specialist "
                        "coverage required."
                    ),
                )
            )

    tasks = list(
        tasks_by_specialist.values()
    )

    # All mandatory assessments exist and
    # no additional work has been requested.

    if not tasks:

        completed_plan = InvestigationPlan(
            action=SupervisorAction.COMPLETE,
            reasoning=proposed_plan.reasoning,
            tasks=[],
        )

        return Command(
            update={
                "plan": completed_plan,
                "termination_reason": (
                    "SUPERVISOR_COMPLETED"
                ),
                "status": "INVESTIGATION_COMPLETED",
            },
            goto="aggregate_findings",
        )

    enforced_plan = InvestigationPlan(
        action=SupervisorAction.DELEGATE,
        reasoning=(
            proposed_plan.reasoning
            + (
                " Mandatory specialist coverage enforced."
                if missing
                else ""
            )
        ),
        tasks=tasks,
    )

    return Command(
        update={
            "plan": enforced_plan,
            "round_number": round_number + 1,
            "status": "INVESTIGATION_IN_PROGRESS",
        },
        goto="dispatch",
    )


def dispatch(
    state: SupervisorState,
) -> dict:

    # Routing is handled by dispatch_workers.

    return {}


def dispatch_workers(
    state: SupervisorState,
) -> list[Send]:

    release = state["release"]

    plan = state["plan"]

    round_number = state["round_number"]

    executions = state.get(
        "specialist_results",
        {},
    )

    workers = []

    for task in plan.tasks:

        worker_input = {
            "release": release,
            "task": task,
            "round_number": round_number,
        }

        previous = executions.get(
            task.specialist.value
        )

        if previous is not None:

            worker_input["previous_execution"] = (
                previous
            )

        workers.append(
            Send(
                "specialist_worker",
                worker_input,
            )
        )

    return workers


def execute_worker(
    state: WorkerState,
) -> dict:

    settings = get_settings()

    release = state["release"]

    task = state["task"]

    specialist = task.specialist

    round_number = state["round_number"]

    previous = state.get(
        "previous_execution"
    )

    question = (
        f"Investigate release {release.release_id}, "
        f"service {release.service_name}, "
        f"version {release.version}. "
        f"Environment: {release.environment.value}.\n\n"
        f"Investigation round: {round_number}\n"
        f"Supervisor objective: {task.objective}\n"
        f"Delegation reason: {task.reason}\n\n"
        "Retrieve your assigned evidence and policies. "
        "Perform a complete assessment of all "
        "applicable policies, including the "
        "supervisor's requested objective."
    )

    if previous is not None:

        question += (
            "\n\nPrevious assessment:\n"
            + previous.report.model_dump_json(
                indent=2
            )
            + "\n\nReassess the previous report "
            "against the original evidence and policies. "
            "Correct any inaccuracies or omissions. "
            "Return a complete replacement assessment, "
            "not just the changed findings."
        )

    started_at = time.perf_counter()

    graph = create_specialist_graph(
        release,
        specialist,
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
                f"{specialist.value.lower()}"
                f"_round_{round_number}"
            ),
            "metadata": {
                "release_id": release.release_id,
                "specialist": specialist.value,
                "investigation_round": round_number,
                "workflow_version": "supervisor",
            },
            "tags": [
                "release-advisor",
                "supervisor-worker",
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
            "Required tools did not complete successfully"
        )

    report = result["report"]

    if report.release_id != release.release_id:

        raise ValueError(
            "Worker release ID mismatch"
        )

    if report.specialist != specialist:

        raise ValueError(
            "Worker specialist identity mismatch"
        )

    execution = SpecialistExecution(
        specialist=specialist,
        report=report,
        duration_seconds=(
            completed_at - started_at
        ),
        tool_calls=tool_calls,
        successful_tool_calls=successful_tool_calls,
        started_at=started_at,
        completed_at=completed_at,
    )

    history_key = (
        f"{round_number}:{specialist.value}"
    )

    return {
        "specialist_results": {
            specialist.value: execution,
        },
        "execution_history": {
            history_key: execution,
        },
    }


def aggregate_supervisor_findings(
    state: SupervisorState,
) -> dict:

    executions = list(
        state["specialist_results"].values()
    )

    aggregator = RiskAggregator()

    report = aggregator.aggregate(
        release=state["release"],
        executions=executions,
    )

    return {
        "report": report,
        "status": "AGGREGATION_COMPLETED",
    }
