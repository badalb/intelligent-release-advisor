
import argparse
import json
import time

from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone

from app.config import PROJECT_ROOT

from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
    build_trace_config,
)

from app.observability.observed_graph import (
    create_observed_graph,
)

from app.observability.stream_observer import (
    StreamObserver,
)

from app.observability.trace_analyzer import (
    TraceAnalyzer,
)


REPORT_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "observability"
)


def print_json(value):

    print(
        json.dumps(
            value,
            indent=2,
            default=str,
        )
    )


def initial_state(
    release_id: str,
) -> dict:

    return {
        "release_id": release_id,
        "reassessment_attempts": 0,
        "reflection_attempts": 0,
        "validation_history": [],
        "reconciliation_history": [],
        "normalization_history": [],
        "enforcement_errors": [],
    }


def summarize_result(
    result: dict,
) -> dict:

    report = result.get("report")

    accepted = (
        result.get("status") == "COMPLETED"
        and report is not None
    )

    executions = result.get(
        "execution_history",
        {},
    )

    validation = result.get(
        "validation_result"
    )

    reconciliation = result.get(
        "reconciliation"
    )

    return {
        "status": result.get("status"),

        "recommendation": (
            report.recommendation.value
            if accepted
            else "WITHHELD"
        ),

        "risk_level": (
            report.risk_level.value
            if accepted
            else None
        ),

        "blocker_ids": (
            sorted(
                finding.policy_id
                for finding in report.blockers
            )
            if accepted
            else []
        ),

        "condition_ids": (
            sorted(
                finding.policy_id
                for finding in report.conditions
            )
            if accepted
            else []
        ),

        "reflection_attempts": result.get(
            "reflection_attempts",
            0,
        ),

        "specialist_executions": len(
            executions
        ),

        "specialist_tool_calls": sum(
            execution.tool_calls
            for execution in executions.values()
        ),

        "validation": (
            validation.outcome.value
            if validation
            else None
        ),

        "policy_compliant": (
            reconciliation.compliant
            if reconciliation
            else None
        ),

        "enforcement_errors": result.get(
            "enforcement_errors",
            [],
        ),
    }


def execute_workflow(
    client,
    release_id: str,
    experiment_id: str,
    fault: str,
    show_tokens: bool,
) -> dict:

    run_id = uuid4()

    graph = create_observed_graph(
        fault=fault
    )

    config = build_trace_config(
        release_id=release_id,
        experiment_id=experiment_id,
        fault=fault,
        run_id=run_id,
    )

    observer = StreamObserver(
        show_tokens=show_tokens
    )

    print(
        "\n========== WORKFLOW EXECUTION =========="
    )

    print("Release ID:", release_id)

    print("Experiment ID:", experiment_id)

    print("Fault:", fault)

    print("Root run ID:", run_id)

    start = time.perf_counter()

    with release_tracing(client):

        for namespace, mode, payload in graph.stream(
            initial_state(release_id),
            config=config,
            stream_mode=[
                "values",
                "updates",
                "messages",
                "custom",
            ],
            subgraphs=True,
        ):

            observer.handle(
                namespace,
                mode,
                payload,
            )

    duration = (
        time.perf_counter()
        - start
    )

    result = observer.latest_state

    if not result:

        raise RuntimeError(
            "No final root state was captured."
        )

    summary = summarize_result(
        result
    )

    stream_summary = observer.summary()

    print(
        "\n========== WORKFLOW RESULT =========="
    )

    print_json(summary)

    print(
        "\n========== STREAM SUMMARY =========="
    )

    print_json(stream_summary)

    trace_metrics = None

    trace_error = None

    try:

        print(
            "\n========== LANGSMITH TRACE =========="
        )

        client.flush()

        analyzer = TraceAnalyzer(
            client
        )

        root = analyzer.load_trace(
            run_id
        )

        trace_metrics = analyzer.analyze(
            root
        )

        print_json(trace_metrics)

    except Exception as exc:

        trace_error = (
            f"{type(exc).__name__}: {exc}"
        )

        print(
            "Trace analysis unavailable:",
            trace_error,
        )

    return {
        "release_id": release_id,

        "experiment_id": experiment_id,

        "run_id": str(run_id),

        "fault": fault,

        "execution_duration_seconds": (
            round(duration, 3)
        ),

        "workflow_result": summary,

        "stream_summary": stream_summary,

        "trace_metrics": trace_metrics,

        "trace_error": trace_error,
    }


def complete_metric(
    result: dict,
    field: str,
):

    trace = result.get(
        "trace_metrics"
    )

    if not trace:

        return None

    metric = trace.get(
        field,
        {},
    )

    if not metric.get("complete"):

        return None

    return metric.get("value")


def compare_results(
    normal: dict,
    reflection: dict,
) -> dict:

    normal_duration = normal[
        "execution_duration_seconds"
    ]

    reflection_duration = reflection[
        "execution_duration_seconds"
    ]

    normal_result = normal[
        "workflow_result"
    ]

    reflection_result = reflection[
        "workflow_result"
    ]

    normal_trace = (
        normal.get("trace_metrics")
        or {}
    )

    reflection_trace = (
        reflection.get("trace_metrics")
        or {}
    )

    normal_tokens = complete_metric(
        normal,
        "total_tokens",
    )

    reflection_tokens = complete_metric(
        reflection,
        "total_tokens",
    )

    return {
        "normal_duration_seconds": (
            normal_duration
        ),

        "reflection_duration_seconds": (
            reflection_duration
        ),

        "observed_duration_difference_seconds": (
            round(
                reflection_duration
                - normal_duration,
                3,
            )
        ),

        "observed_latency_ratio": (
            round(
                reflection_duration
                / normal_duration,
                3,
            )
            if normal_duration > 0
            else None
        ),

        "normal_llm_calls": (
            normal_trace.get("llm_calls")
        ),

        "reflection_llm_calls": (
            reflection_trace.get("llm_calls")
        ),

        "normal_total_tokens": normal_tokens,

        "reflection_total_tokens": (
            reflection_tokens
        ),

        "additional_reported_tokens": (
            reflection_tokens - normal_tokens
            if normal_tokens is not None
            and reflection_tokens is not None
            else None
        ),

        "normal_specialist_executions": (
            normal_result[
                "specialist_executions"
            ]
        ),

        "reflection_specialist_executions": (
            reflection_result[
                "specialist_executions"
            ]
        ),

        "normal_reflection_attempts": (
            normal_result[
                "reflection_attempts"
            ]
        ),

        "fault_run_reflection_attempts": (
            reflection_result[
                "reflection_attempts"
            ]
        ),

        "same_accepted_policy_outcome": (
            normal_result["status"] == "COMPLETED"
            and reflection_result["status"] == "COMPLETED"
            and normal_result["recommendation"]
            == reflection_result["recommendation"]
            and normal_result["blocker_ids"]
            == reflection_result["blocker_ids"]
            and normal_result["condition_ids"]
            == reflection_result["condition_ids"]
        ),

        "normal_recorded_llm_cost_usd": (
            normal_trace.get(
                "recorded_llm_cost_usd"
            )
        ),

        "reflection_recorded_llm_cost_usd": (
            reflection_trace.get(
                "recorded_llm_cost_usd"
            )
        ),
    }


def save_report(
    report: dict,
    filename: str,
) -> Path:

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = REPORT_DIRECTORY / filename

    path.write_text(
        json.dumps(
            report,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    return path


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Release advisor observability "
            "and LangSmith trace analysis"
        )
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--mode",
        choices=[
            "normal",
            "reflection",
            "compare",
        ],
        default="compare",
    )

    parser.add_argument(
        "--show-tokens",
        action="store_true",
    )

    parser.add_argument(
        "--trace-id",
    )

    args = parser.parse_args()

    client = create_langsmith_client()

    if args.trace_id:

        analyzer = TraceAnalyzer(
            client
        )

        root = analyzer.load_trace(
            args.trace_id
        )

        metrics = analyzer.analyze(
            root
        )

        print_json(metrics)

        path = save_report(
            metrics,
            f"trace-{root.id}.json",
        )

        print("Report saved:", path)

        return

    experiment_id = (
        f"phase10-{uuid4().hex[:12]}"
    )

    report = {
        "experiment_id": experiment_id,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "release_id": args.release_id,

        "mode": args.mode,

        "runs": [],
    }

    if args.mode in {
        "normal",
        "compare",
    }:

        normal = execute_workflow(
            client=client,
            release_id=args.release_id,
            experiment_id=experiment_id,
            fault="none",
            show_tokens=args.show_tokens,
        )

        report["runs"].append(
            normal
        )

    if args.mode in {
        "reflection",
        "compare",
    }:

        reflection = execute_workflow(
            client=client,
            release_id=args.release_id,
            experiment_id=experiment_id,
            fault="missing-policy",
            show_tokens=args.show_tokens,
        )

        report["runs"].append(
            reflection
        )

    if args.mode == "compare":

        comparison = compare_results(
            normal,
            reflection,
        )

        report["comparison"] = comparison

        print(
            "\n========== COMPARISON =========="
        )

        print_json(comparison)

    path = save_report(
        report,
        f"{experiment_id}.json",
    )

    print(
        "\n========== REPORT =========="
    )

    print("Report saved:", path)


if __name__ == "__main__":

    main()
