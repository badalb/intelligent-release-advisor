
import argparse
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

from app.nodes.baseline_nodes import (
    load_evidence,
)

from app.graphs.specialist_graph import (
    create_specialist_graph,
)


def run_specialist(
    release,
    specialist: SpecialistType,
):

    settings = get_settings()

    graph = create_specialist_graph(
        release,
        specialist,
    )

    print(
        f"\n========== "
        f"{specialist.value} AGENT "
        f"=========="
    )

    question = (
        f"Investigate release {release.release_id}, "
        f"service {release.service_name}, "
        f"version {release.version}. "
        f"Environment: {release.environment.value}. "
        "Retrieve your assigned evidence and policies "
        "and perform a complete assessment."
    )

    start_time = time.perf_counter()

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
                "workflow_version": "v2-development",
            },
            "tags": [
                "release-advisor",
                "specialist",
                specialist.value.lower(),
            ],
        },
    )

    duration = (
        time.perf_counter() - start_time
    )

    print("\nTool execution:")

    tool_calls = 0

    for message in result["messages"]:

        if isinstance(message, AIMessage):

            for call in message.tool_calls:

                tool_calls += 1

                print(
                    "  Requested:",
                    call["name"],
                )

        elif isinstance(message, ToolMessage):

            print(
                "  Returned:",
                message.name,
                "| Status:",
                message.status,
            )

    report = result["report"]

    print("\nSpecialist report:")

    print(
        report.model_dump_json(
            indent=2
        )
    )

    print("\nExecution summary:")

    print("Risk level:", report.risk_level.value)

    print("Blockers:", len(report.blockers))

    print("Conditions:", len(report.conditions))

    print("Tool calls:", tool_calls)

    print(
        "Duration:",
        round(duration, 2),
        "seconds",
    )

    return report


def main():

    parser = argparse.ArgumentParser(
        description="Run release specialist agents"
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--specialist",
        default="ALL",
        choices=[
            "ALL",
            *[
                specialist.value
                for specialist in SpecialistType
            ],
        ],
    )

    args = parser.parse_args()

    release = load_evidence({
        "release_id": args.release_id
    })["release"]

    if args.specialist == "ALL":

        specialists = list(SpecialistType)

    else:

        specialists = [
            SpecialistType(args.specialist)
        ]

    reports = []

    start_time = time.perf_counter()

    for specialist in specialists:

        report = run_specialist(
            release,
            specialist,
        )

        reports.append(report)

    duration = (
        time.perf_counter() - start_time
    )

    print("\n========== CONSOLIDATED SUMMARY ==========")

    print("Release ID:", release.release_id)

    print("Specialists executed:", len(reports))

    blocker_count = 0
    condition_count = 0

    for report in reports:

        blocker_count += len(report.blockers)
        condition_count += len(report.conditions)

        print(
            f"\n{report.specialist.value}:"
        )

        print(
            "  Blockers:",
            [
                finding.policy_id
                for finding in report.blockers
            ],
        )

        print(
            "  Conditions:",
            [
                finding.policy_id
                for finding in report.conditions
            ],
        )

    print("\nTotal blockers:", blocker_count)

    print("Total conditions:", condition_count)

    print(
        "Total duration:",
        round(duration, 2),
        "seconds",
    )


if __name__ == "__main__":
    main()
