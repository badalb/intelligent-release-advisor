
import argparse
import time

from app.config import get_settings

from app.graphs.baseline_graph import (
    create_baseline_graph,
)


def main():

    parser = argparse.ArgumentParser(
        description="Run baseline release advisor"
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    args = parser.parse_args()

    settings = get_settings()

    graph = create_baseline_graph()

    print("\n========== GRAPH ==========\n")

    print(
        graph.get_graph().draw_mermaid()
    )

    print("\n========== INVESTIGATION ==========")

    print("Release ID:", args.release_id)

    start_time = time.perf_counter()

    result = graph.invoke(
        {
            "release_id": args.release_id,
        },
        config={
            "recursion_limit": (
                settings.max_graph_steps
            ),
            "run_name": "release_advisor_baseline",
            "metadata": {
                "release_id": args.release_id,
                "workflow_version": "v1",
            },
            "tags": [
                "release-advisor",
                "baseline",
                "v1",
            ],
        },
    )

    duration = (
        time.perf_counter() - start_time
    )

    print("\n========== RELEASE REPORT ==========")

    print(
        result["report"].model_dump_json(
            indent=2
        )
    )

    print("\n========== EXECUTION SUMMARY ==========")

    print("Status:", result["status"])

    print(
        "Recommendation:",
        result["report"].recommendation.value,
    )

    print(
        "Blockers:",
        len(result["report"].blockers),
    )

    print(
        "Conditions:",
        len(result["report"].conditions),
    )

    print(
        "Validation errors:",
        result["validation_errors"],
    )

    print(
        "Duration:",
        round(duration, 2),
        "seconds",
    )


if __name__ == "__main__":
    main()
