
from collections import Counter, defaultdict
from decimal import Decimal
from math import ceil
from statistics import mean, median

from app.observability.trace_analyzer import (
    TraceAnalyzer,
)


def percentile(
    values: list[float],
    p: float,
):

    if not values:

        return None

    ordered = sorted(values)

    index = max(
        0,
        ceil(p / 100 * len(ordered)) - 1,
    )

    return ordered[index]


def aggregate_usage(
    runs: list,
    attribute: str,
    monetary: bool = False,
) -> dict:

    values = [
        getattr(run, attribute, None)
        for run in runs
    ]

    reported = [
        value
        for value in values
        if value is not None
    ]

    if monetary:

        total = (
            sum(
                Decimal(str(value))
                for value in reported
            )
            if reported
            else None
        )

        total = (
            str(total)
            if total is not None
            else None
        )

    else:

        total = (
            sum(reported)
            if reported
            else None
        )

    return {
        "value": total,
        "reported_runs": len(reported),
        "total_runs": len(runs),
        "complete": (
            bool(runs)
            and len(reported) == len(runs)
        ),
    }


def get_duration(run):

    if not run.start_time or not run.end_time:

        return None

    return (
        run.end_time - run.start_time
    ).total_seconds()


def get_metadata(run) -> dict:

    extra = run.extra or {}

    return extra.get("metadata") or {}


def summarize_llm_run(run) -> dict:

    metadata = get_metadata(run)

    return {
        "run_id": str(run.id),
        "name": run.name,
        "specialist": metadata.get(
            "specialist"
        ),
        "investigation_round": metadata.get(
            "investigation_round"
        ),
        "graph_node": metadata.get(
            "langgraph_node"
        ),
        "duration_seconds": get_duration(
            run
        ),
        "input_tokens": getattr(
            run,
            "prompt_tokens",
            None,
        ),
        "output_tokens": getattr(
            run,
            "completion_tokens",
            None,
        ),
        "total_tokens": getattr(
            run,
            "total_tokens",
            None,
        ),
        "cost_usd": (
            str(run.total_cost)
            if getattr(
                run,
                "total_cost",
                None,
            ) is not None
            else None
        ),
        "error": run.error,
    }


class EvaluationTraceAnalyzer:

    def __init__(self, client):

        self.trace_analyzer = TraceAnalyzer(
            client
        )

    def analyze_release(
        self,
        row: dict,
    ) -> dict:

        release_id = row["release_id"]

        run_id = row["run_id"]

        root = self.trace_analyzer.load_trace(
            run_id
        )

        runs = self.trace_analyzer.flatten_runs(
            root
        )

        llm_runs = [
            run
            for run in runs
            if run.run_type == "llm"
        ]

        tool_runs = [
            run
            for run in runs
            if run.run_type == "tool"
        ]

        error_runs = [
            run
            for run in runs
            if run.error
        ]

        unfinished_runs = [
            run
            for run in runs
            if run.end_time is None
        ]

        outputs = row["outputs"]

        expected_tool_calls = outputs.get(
            "tool_calls"
        )

        llm_details = [
            summarize_llm_run(run)
            for run in llm_runs
        ]

        specialist_counts = Counter(
            detail["specialist"]
            or "UNATTRIBUTED"
            for detail in llm_details
        )

        durations = [
            detail["duration_seconds"]
            for detail in llm_details
            if detail["duration_seconds"]
            is not None
        ]

        slowest_llm_runs = sorted(
            llm_details,
            key=lambda item: (
                item["duration_seconds"] or 0
            ),
            reverse=True,
        )[:5]

        return {
            "release_id": release_id,
            "run_id": run_id,
            "recommendation": outputs.get(
                "recommendation"
            ),
            "workflow_duration_seconds": (
                outputs.get("duration_seconds")
            ),
            "trace_duration_seconds": (
                get_duration(root)
            ),
            "specialist_executions": (
                outputs.get(
                    "specialist_executions",
                    0,
                )
            ),
            "reflection_attempts": (
                outputs.get(
                    "reflection_attempts",
                    0,
                )
            ),
            "total_traced_runs": len(runs),
            "run_types": dict(
                Counter(
                    run.run_type
                    for run in runs
                )
            ),
            "llm_calls": len(llm_runs),
            "tool_calls": len(tool_runs),
            "expected_tool_calls": (
                expected_tool_calls
            ),
            "tool_count_matches": (
                len(tool_runs)
                == expected_tool_calls
            ),
            "input_tokens": aggregate_usage(
                llm_runs,
                "prompt_tokens",
            ),
            "output_tokens": aggregate_usage(
                llm_runs,
                "completion_tokens",
            ),
            "total_tokens": aggregate_usage(
                llm_runs,
                "total_tokens",
            ),
            "cost_usd": aggregate_usage(
                llm_runs,
                "total_cost",
                monetary=True,
            ),
            "llm_calls_by_specialist": dict(
                specialist_counts
            ),
            "aggregate_llm_duration_seconds": (
                round(sum(durations), 3)
            ),
            "error_run_count": len(
                error_runs
            ),
            "unfinished_run_count": len(
                unfinished_runs
            ),
            "errors": [
                {
                    "run_id": str(run.id),
                    "name": run.name,
                    "error": run.error,
                }
                for run in error_runs
            ],
            "slowest_llm_runs": (
                slowest_llm_runs
            ),
            "llm_runs": llm_details,
        }


def combine_usage(
    rows: list[dict],
    metric: str,
    expected_count: int,
    monetary: bool = False,
) -> dict:

    reported_runs = sum(
        row[metric]["reported_runs"]
        for row in rows
    )

    total_runs = sum(
        row[metric]["total_runs"]
        for row in rows
    )

    values = [
        row[metric]["value"]
        for row in rows
        if row[metric]["value"] is not None
    ]

    if monetary:

        value = (
            sum(
                Decimal(str(item))
                for item in values
            )
            if values
            else None
        )

        value = (
            str(value)
            if value is not None
            else None
        )

    else:

        value = (
            sum(values)
            if values
            else None
        )

    complete = (
        len(rows) == expected_count
        and bool(rows)
        and all(
            row[metric]["complete"]
            for row in rows
        )
    )

    return {
        "value": value,
        "reported_runs": reported_runs,
        "total_runs": total_runs,
        "coverage": (
            round(
                reported_runs / total_runs,
                4,
            )
            if total_runs
            else 0.0
        ),
        "complete": complete,
    }


def summarize_evaluation_traces(
    rows: list[dict],
    expected_count: int,
    failures: list[dict],
) -> dict:

    total_llm_calls = sum(
        row["llm_calls"]
        for row in rows
    )

    total_tool_calls = sum(
        row["tool_calls"]
        for row in rows
    )

    specialist_executions = sum(
        row["specialist_executions"]
        for row in rows
    )

    input_tokens = combine_usage(
        rows,
        "input_tokens",
        expected_count,
    )

    output_tokens = combine_usage(
        rows,
        "output_tokens",
        expected_count,
    )

    total_tokens = combine_usage(
        rows,
        "total_tokens",
        expected_count,
    )

    cost = combine_usage(
        rows,
        "cost_usd",
        expected_count,
        monetary=True,
    )

    durations = [
        row["workflow_duration_seconds"]
        for row in rows
        if row["workflow_duration_seconds"]
        is not None
    ]

    specialist_counts = Counter()

    for row in rows:

        specialist_counts.update(
            row["llm_calls_by_specialist"]
        )

    decision_groups = defaultdict(list)

    for row in rows:

        decision_groups[
            row["recommendation"]
        ].append(row)

    decision_summary = {}

    for decision, group in decision_groups.items():

        group_durations = [
            row["workflow_duration_seconds"]
            for row in group
            if row["workflow_duration_seconds"]
            is not None
        ]

        decision_summary[decision] = {
            "releases": len(group),
            "mean_llm_calls": round(
                mean(
                    row["llm_calls"]
                    for row in group
                ),
                3,
            ),
            "mean_duration_seconds": (
                round(
                    mean(group_durations),
                    3,
                )
                if group_durations
                else None
            ),
        }

    trace_coverage_complete = (
        len(rows) == expected_count
        and not failures
        and all(
            row["tool_count_matches"]
            and row["unfinished_run_count"] == 0
            and row["llm_calls"] > 0
            for row in rows
        )
    )

    slowest_releases = sorted(
        rows,
        key=lambda row: (
            row["workflow_duration_seconds"]
            or 0
        ),
        reverse=True,
    )[:5]

    slowest_llm_runs = []

    for row in rows:

        for run in row["llm_runs"]:

            slowest_llm_runs.append({
                "release_id": row["release_id"],
                **run,
            })

    slowest_llm_runs.sort(
        key=lambda run: (
            run["duration_seconds"] or 0
        ),
        reverse=True,
    )

    average_cost = None

    if (
        trace_coverage_complete
        and cost["complete"]
        and rows
    ):

        average_cost = str(
            Decimal(cost["value"])
            / Decimal(len(rows))
        )

    average_tokens = None

    if (
        trace_coverage_complete
        and total_tokens["complete"]
        and rows
    ):

        average_tokens = round(
            total_tokens["value"] / len(rows),
            2,
        )

    return {
        "expected_releases": expected_count,
        "analyzed_releases": len(rows),
        "failed_trace_retrievals": len(
            failures
        ),
        "trace_coverage_complete": (
            trace_coverage_complete
        ),
        "total_traced_runs": sum(
            row["total_traced_runs"]
            for row in rows
        ),
        "total_llm_calls": total_llm_calls,
        "total_tool_calls": total_tool_calls,
        "total_specialist_executions": (
            specialist_executions
        ),
        "mean_llm_calls_per_release": (
            round(
                total_llm_calls / len(rows),
                3,
            )
            if rows
            else None
        ),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "total_cost_usd": cost,
        "mean_tokens_per_release": (
            average_tokens
        ),
        "mean_cost_per_release_usd": (
            average_cost
        ),
        "mean_duration_seconds": (
            round(mean(durations), 3)
            if durations
            else None
        ),
        "median_duration_seconds": (
            round(median(durations), 3)
            if durations
            else None
        ),
        "p95_duration_seconds": percentile(
            durations,
            95,
        ),
        "aggregate_llm_duration_seconds": (
            round(
                sum(
                    row[
                        "aggregate_llm_duration_seconds"
                    ]
                    for row in rows
                ),
                3,
            )
        ),
        "llm_calls_by_specialist": dict(
            specialist_counts
        ),
        "decision_summary": decision_summary,
        "tool_count_mismatches": [
            {
                "release_id": row["release_id"],
                "expected": (
                    row["expected_tool_calls"]
                ),
                "actual": row["tool_calls"],
            }
            for row in rows
            if not row["tool_count_matches"]
        ],
        "error_run_count": sum(
            row["error_run_count"]
            for row in rows
        ),
        "unfinished_run_count": sum(
            row["unfinished_run_count"]
            for row in rows
        ),
        "slowest_releases": [
            {
                "release_id": row["release_id"],
                "duration_seconds": (
                    row["workflow_duration_seconds"]
                ),
                "llm_calls": row["llm_calls"],
                "specialist_executions": (
                    row["specialist_executions"]
                ),
                "slowest_llm_runs": (
                    row["slowest_llm_runs"]
                ),
            }
            for row in slowest_releases
        ],
        "slowest_llm_runs": (
            slowest_llm_runs[:10]
        ),
        "failures": failures,
    }
