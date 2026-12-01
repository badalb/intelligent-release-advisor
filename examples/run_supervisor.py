
import argparse
import time

from collections import defaultdict

from app.config import get_settings

from app.graphs.supervisor_graph import (
    create_supervisor_graph,
)

from examples.run_parallel import (
    evaluate_policy_coverage,
)


def main():

    parser = argparse.ArgumentParser(
        description="Run supervisor release advisor"
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=5,
    )

    args = parser.parse_args()

    if args.max_concurrency < 1:

        parser.error(
            "--max-concurrency must be positive"
        )

    settings = get_settings()

    graph = create_supervisor_graph()

    print("\n========== GRAPH ==========\n")

    print(
        graph.get_graph().draw_mermaid()
    )

    print("\n========== INVESTIGATION ==========")

    print("Release ID:", args.release_id)

    print(
        "Maximum delegation rounds:",
        settings.max_supervisor_rounds,
    )

    print(
        "Maximum concurrency:",
        args.max_concurrency,
    )

    start_time = time.perf_counter()

    result = None

    initial_state = {
        "release_id": args.release_id,
        "round_number": 0,
        "specialist_results": {},
        "execution_history": {},
    }

    config = {
        "recursion_limit": settings.max_graph_steps,
        "max_concurrency": args.max_concurrency,
        "run_name": "release_advisor_supervisor",
        "metadata": {
            "release_id": args.release_id,
            "workflow_version": "supervisor",
        },
        "tags": [
            "release-advisor",
            "supervisor",
            "dynamic-delegation",
        ],
    }

    previous_plan_signature = None

    # Stream full parent state after graph steps.
    # Retain the final state for evaluation.

    for snapshot in graph.stream(
        initial_state,
        config=config,
        stream_mode="values",
    ):

        result = snapshot

        plan = snapshot.get("plan")

        if plan is None:

            continue

        round_number = snapshot.get(
            "round_number",
            0,
        )

        signature = (
            round_number,
            plan.model_dump_json(),
        )

        if signature == previous_plan_signature:

            continue

        previous_plan_signature = signature

        print(
            "\n========== SUPERVISOR PLAN =========="
        )

        print("Round:", round_number)

        print("Action:", plan.action.value)

        print("Reasoning:", plan.reasoning)

        for task in plan.tasks:

            print(
                f"\n  Specialist: "
                f"{task.specialist.value}"
            )

            print(
                "  Objective:",
                task.objective,
            )

            print(
                "  Reason:",
                task.reason,
            )

    duration = (
        time.perf_counter() - start_time
    )

    if result is None or "report" not in result:

        raise RuntimeError(
            "Workflow did not produce a final report"
        )

    history = result["execution_history"]

    latest = result["specialist_results"]

    grouped = defaultdict(list)

    for key, execution in history.items():

        round_number = int(
            key.split(":", 1)[0]
        )

        grouped[round_number].append(
            execution
        )

    print(
        "\n========== EXECUTION HISTORY =========="
    )

    for round_number in sorted(grouped):

        executions = grouped[round_number]

        print(
            f"\nRound {round_number}:"
        )

        for execution in sorted(
            executions,
            key=lambda item: item.specialist.value,
        ):

            print(
                f"  {execution.specialist.value}: "
                f"{execution.duration_seconds:.2f}s"
            )

            print(
                "    Blockers:",
                [
                    finding.policy_id
                    for finding in execution.report.blockers
                ],
            )

            print(
                "    Conditions:",
                [
                    finding.policy_id
                    for finding in execution.report.conditions
                ],
            )

        round_start = min(
            execution.started_at
            for execution in executions
        )

        round_end = max(
            execution.completed_at
            for execution in executions
        )

        print(
            "  Round worker wall time:",
            f"{round_end - round_start:.2f}s",
        )

    print(
        "\n========== RELEASE REPORT =========="
    )

    report = result["report"]

    print(
        report.model_dump_json(
            indent=2
        )
    )

    print(
        "\n========== POLICY EVALUATION =========="
    )

    evaluate_policy_coverage(
        args.release_id,
        report,
    )

    print(
        "\n========== EXECUTION SUMMARY =========="
    )

    print(
        "Status:",
        result["status"],
    )

    print(
        "Recommendation:",
        report.recommendation.value,
    )

    print(
        "Delegation rounds:",
        result["round_number"],
    )

    print(
        "Termination reason:",
        result.get("termination_reason"),
    )

    print(
        "Unique specialists:",
        len(latest),
    )

    print(
        "Total specialist executions:",
        len(history),
    )

    print(
        "Reinvestigations:",
        len(history) - len(latest),
    )

    print(
        "Blockers:",
        len(report.blockers),
    )

    print(
        "Conditions:",
        len(report.conditions),
    )

    print(
        "Total tool calls:",
        sum(
            execution.tool_calls
            for execution in history.values()
        ),
    )

    print(
        "Successful tool calls:",
        sum(
            execution.successful_tool_calls
            for execution in history.values()
        ),
    )

    print(
        "Validation errors:",
        result["validation_errors"],
    )

    print(
        "Total worker time:",
        f"{sum(e.duration_seconds for e in history.values()):.2f}s",
    )

    print(
        "End-to-end duration:",
        f"{duration:.2f}s",
    )


if __name__ == "__main__":

    main()
