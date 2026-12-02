import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.config import PROJECT_ROOT

from app.observability.tracing import (
    create_langsmith_client,
)

from app.evaluation.trace_metrics import (
    EvaluationTraceAnalyzer,
    summarize_evaluation_traces,
)


REPORT_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "reports"
)

SUPPORTED_VERSIONS = {
    "v3-enforced",
    "v4-optimized",
}


def load_baseline(path: Path) -> dict:

    report = json.loads(
        path.read_text(encoding="utf-8")
    )

    if report.get("cached_predictions"):
        raise ValueError(
            "Use the original workflow experiment, "
            "not the cached rejudged experiment."
        )

    if report.get("workflow_version") not in SUPPORTED_VERSIONS:
        raise ValueError(
            "Expected V3 or V4 workflow report."
        )

    rows = report.get("results", [])

    if not rows:
        raise ValueError(
            "No evaluation results found."
        )

    expected_count = report["summary"][
        "expected_examples"
    ]

    if len(rows) != expected_count:
        raise ValueError(
            "Evaluation is incomplete."
        )

    release_ids = [
        row["release_id"]
        for row in rows
    ]

    run_ids = [
        row["run_id"]
        for row in rows
    ]

    if len(set(release_ids)) != len(rows):
        raise ValueError(
            "Duplicate release IDs."
        )

    if len(set(run_ids)) != len(rows):
        raise ValueError(
            "Duplicate trace run IDs."
        )

    return report


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Analyze existing LangSmith "
            "evaluation traces."
        )
    )

    parser.add_argument(
        "--baseline-report",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    baseline = load_baseline(
        args.baseline_report
    )

    client = create_langsmith_client()

    analyzer = EvaluationTraceAnalyzer(client)

    source_rows = sorted(
        baseline["results"],
        key=lambda row: row["release_id"],
    )

    expected_count = len(source_rows)

    print("\n========== TRACE ANALYSIS ==========")

    print(
        "Workflow version:",
        baseline["workflow_version"],
    )

    print(
        "Source experiment:",
        baseline["experiment_name"],
    )

    print("Release traces:", expected_count)
    print("New LLM calls: 0")

    started_at = perf_counter()

    rows = []
    failures = []

    for index, source_row in enumerate(
        source_rows,
        start=1,
    ):

        release_id = source_row["release_id"]

        print(
            f"[{index:02d}/{expected_count:02d}] "
            f"Analyzing {release_id} ...",
            flush=True,
        )

        try:

            result = analyzer.analyze_release(
                source_row
            )

            rows.append(result)

            print(
                f"  LLM calls: "
                f"{result['llm_calls']} | "
                f"Tools: "
                f"{result['tool_calls']} | "
                f"Tokens: "
                f"{result['total_tokens']['value']} | "
                f"Cost USD: "
                f"{result['cost_usd']['value']}",
                flush=True,
            )

            if not result["tool_count_matches"]:

                print(
                    "  WARNING: Tool count mismatch.",
                    flush=True,
                )

        except Exception as exc:

            failures.append({
                "release_id": release_id,
                "run_id": source_row["run_id"],
                "error_type": type(exc).__name__,
                "error": str(exc),
            })

            print(
                f"  FAILED: {exc}",
                flush=True,
            )

    summary = summarize_evaluation_traces(
        rows,
        expected_count,
        failures,
    )

    baseline_summary = baseline["summary"]

    verification = {
        "all_traces_retrieved": (
            len(rows) == expected_count
        ),
        "tool_calls_match_baseline": (
            summary["total_tool_calls"]
            == baseline_summary["total_tool_calls"]
        ),
        "specialist_executions_match_baseline": (
            summary["total_specialist_executions"]
            == baseline_summary[
                "total_specialist_executions"
            ]
        ),
        "trace_coverage_complete": (
            summary["trace_coverage_complete"]
        ),
        "input_token_coverage_complete": (
            summary["input_tokens"]["complete"]
        ),
        "output_token_coverage_complete": (
            summary["output_tokens"]["complete"]
        ),
        "total_token_coverage_complete": (
            summary["total_tokens"]["complete"]
        ),
        "cost_coverage_complete": (
            summary["total_cost_usd"]["complete"]
        ),
    }

    report = {
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source_experiment": (
            baseline["experiment_name"]
        ),
        "dataset_name": baseline["dataset_name"],
        "dataset_id": baseline["dataset_id"],
        "workflow_version": (
            baseline["workflow_version"]
        ),
        "analysis_duration_seconds": round(
            perf_counter() - started_at,
            3,
        ),
        "summary": summary,
        "verification": verification,
        "results": rows,
    }

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        REPORT_DIRECTORY
        / (
            f"{baseline['experiment_name']}"
            "-trace-metrics.json"
        )
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    compact_summary = {
        key: value
        for key, value in summary.items()
        if key not in {
            "slowest_releases",
            "slowest_llm_runs",
        }
    }

    print("\n========== TRACE SUMMARY ==========")

    print(
        json.dumps(
            compact_summary,
            indent=2,
        )
    )

    print("\n========== SLOWEST RELEASES ==========")

    for row in summary["slowest_releases"]:

        print(
            f"{row['release_id']} | "
            f"{row['duration_seconds']}s | "
            f"LLM calls: {row['llm_calls']} | "
            f"Specialists: "
            f"{row['specialist_executions']}"
        )

    print("\n========== VERIFICATION ==========")

    print(
        json.dumps(
            verification,
            indent=2,
        )
    )

    print(
        "\nAnalysis duration:",
        report["analysis_duration_seconds"],
        "seconds",
    )

    print("Report saved:", report_path)

    if not all(verification.values()):
        raise SystemExit(2)


if __name__ == "__main__":
    main()