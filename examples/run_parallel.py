
import argparse
import json
import time

from app.config import get_settings

from app.graphs.parallel_graph import (
    create_parallel_graph,
)


def evaluate_policy_coverage(
    release_id,
    report,
):

    settings = get_settings()

    dataset_file = (
        settings.evaluation_path
        / "release_evaluation_dataset.json"
    )

    if not dataset_file.is_file():

        print("Evaluation dataset unavailable")

        return

    examples = json.loads(
        dataset_file.read_text(
            encoding="utf-8"
        )
    )

    example = next(
        (
            item
            for item in examples
            if item["example_id"] == release_id
        ),
        None,
    )

    if example is None:

        print("Reference output unavailable")

        return

    expected = example["outputs"]

    expected_blockers = set(
        expected["expected_blockers"]
    )

    expected_conditions = set(
        expected["expected_conditions"]
    )

    actual_blockers = {
        finding.policy_id
        for finding in report.blockers
    }

    actual_conditions = {
        finding.policy_id
        for finding in report.conditions
    }

    expected_policies = (
        expected_blockers
        | expected_conditions
    )

    actual_policies = (
        actual_blockers
        | actual_conditions
    )

    true_positives = len(
        expected_policies & actual_policies
    )

    precision = (
        true_positives / len(actual_policies)
        if actual_policies
        else 1.0 if not expected_policies else 0.0
    )

    recall = (
        true_positives / len(expected_policies)
        if expected_policies
        else 1.0
    )

    print(
        "Expected decision:",
        expected["expected_decision"],
    )

    print(
        "Actual decision:",
        report.recommendation.value,
    )

    print(
        "Decision correct:",
        report.recommendation.value
        == expected["expected_decision"],
    )

    print(
        "Missing blockers:",
        sorted(
            expected_blockers - actual_blockers
        ),
    )

    print(
        "Missing conditions:",
        sorted(
            expected_conditions - actual_conditions
        ),
    )

    print(
        "Unexpected blockers:",
        sorted(
            actual_blockers - expected_blockers
        ),
    )

    print(
        "Unexpected conditions:",
        sorted(
            actual_conditions - expected_conditions
        ),
    )

    print(
        "Policy precision:",
        f"{precision:.2%}",
    )

    print(
        "Policy recall:",
        f"{recall:.2%}",
    )


def main():

    parser = argparse.ArgumentParser(
        description="Run parallel release advisor"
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

    graph = create_parallel_graph()

    print("\n========== GRAPH ==========\n")

    print(
        graph.get_graph().draw_mermaid()
    )

    print(
        "\n========== INVESTIGATION =========="
    )

    print("Release ID:", args.release_id)

    print(
        "Max concurrency:",
        args.max_concurrency,
    )

    start_time = time.perf_counter()

    result = graph.invoke(
        {
            "release_id": args.release_id,
            "specialist_executions": [],
        },
        config={
            "recursion_limit": (
                settings.max_graph_steps
            ),
            "max_concurrency": (
                args.max_concurrency
            ),
            "run_name": (
                "release_advisor_parallel"
            ),
            "metadata": {
                "release_id": args.release_id,
                "workflow_version": "v2",
                "max_concurrency": (
                    args.max_concurrency
                ),
            },
            "tags": [
                "release-advisor",
                "parallel",
                "v2",
            ],
        },
    )

    duration = (
        time.perf_counter() - start_time
    )

    executions = result[
        "specialist_executions"
    ]

    print(
        "\n========== SPECIALIST EXECUTIONS =========="
    )

    earliest_start = min(
        execution.started_at
        for execution in executions
    )

    latest_completion = max(
        execution.completed_at
        for execution in executions
    )

    for execution in sorted(
        executions,
        key=lambda item: item.started_at,
    ):

        report = execution.report

        start_offset = (
            execution.started_at
            - earliest_start
        )

        end_offset = (
            execution.completed_at
            - earliest_start
        )

        print(
            f"\n{execution.specialist.value}:"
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

        print(
            "  Tool calls:",
            execution.tool_calls,
        )

        print(
            "  Start offset:",
            f"{start_offset:.2f}s",
        )

        print(
            "  End offset:",
            f"{end_offset:.2f}s",
        )

        print(
            "  Duration:",
            f"{execution.duration_seconds:.2f}s",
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

    total_worker_time = sum(
        execution.duration_seconds
        for execution in executions
    )

    longest_worker_time = max(
        execution.duration_seconds
        for execution in executions
    )

    specialist_wall_time = (
        latest_completion - earliest_start
    )

    concurrency_factor = (
        total_worker_time / specialist_wall_time
        if specialist_wall_time > 0
        else 0.0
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
        "Specialists executed:",
        len(executions),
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
            for execution in executions
        ),
    )

    print(
        "Successful tool calls:",
        sum(
            execution.successful_tool_calls
            for execution in executions
        ),
    )

    print(
        "Validation errors:",
        result["validation_errors"],
    )

    print(
        "Total worker time:",
        f"{total_worker_time:.2f}s",
    )

    print(
        "Longest worker time:",
        f"{longest_worker_time:.2f}s",
    )

    print(
        "Specialist wall time:",
        f"{specialist_wall_time:.2f}s",
    )

    print(
        "Effective concurrency:",
        f"{concurrency_factor:.2f}x",
    )

    print(
        "End-to-end duration:",
        f"{duration:.2f}s",
    )


if __name__ == "__main__":
    main()
