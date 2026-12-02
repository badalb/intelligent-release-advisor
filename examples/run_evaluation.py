
import argparse
import json
import math

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from uuid import uuid4

from app.config import (
    PROJECT_ROOT,
    get_settings,
)

from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
)

from app.evaluation.dataset_manager import (
    DatasetManager,
)

from app.evaluation.evaluation_target import (
    create_evaluation_target,
)

from app.evaluation.deterministic_evaluators import (
    deterministic_evaluator,
)

from app.evaluation.judge_evaluator import (
    create_judge_evaluator,
)


REPORT_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "reports"
)


def percentile(
    values: list[float],
    percent: float,
):

    if not values:

        return None

    ordered = sorted(values)

    index = (
        math.ceil(
            percent / 100 * len(ordered)
        ) - 1
    )

    return ordered[
        max(0, index)
    ]


def micro_metrics(
    tp: int,
    fp: int,
    fn: int,
) -> dict:

    precision = (
        tp / (tp + fp)
        if tp + fp else None
    )

    recall = (
        tp / (tp + fn)
        if tp + fn else None
    )

    f1 = None

    if precision is not None and recall is not None:

        f1 = (
            2 * precision * recall
            / (precision + recall)
            if precision + recall else 0.0
        )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def summarize(
    rows: list[dict],
    expected_count: int,
) -> dict:

    scores = defaultdict(list)

    durations = []

    completed = 0

    reflection_count = 0

    total_specialist_executions = 0

    total_tool_calls = 0

    blocker_counts = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
    }

    condition_counts = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
    }

    failed_runs = []

    for row in rows:

        outputs = row["outputs"]

        reference = row["reference_outputs"]

        if row["error"]:

            failed_runs.append({
                "release_id": row["release_id"],
                "error": row["error"],
            })

        if outputs.get("completed"):

            completed += 1

        if outputs.get(
            "reflection_attempts",
            0,
        ) > 0:

            reflection_count += 1

        total_specialist_executions += (
            outputs.get(
                "specialist_executions",
                0,
            )
        )

        total_tool_calls += outputs.get(
            "tool_calls",
            0,
        )

        duration = outputs.get(
            "duration_seconds"
        )

        if duration is not None:

            durations.append(duration)

        for feedback in row["feedback"]:

            score = feedback.get("score")

            if isinstance(score, (int, float)):

                scores[
                    feedback["key"]
                ].append(float(score))

        for counts, actual_key, expected_key in [
            (
                blocker_counts,
                "blocker_ids",
                "expected_blockers",
            ),
            (
                condition_counts,
                "condition_ids",
                "expected_conditions",
            ),
        ]:

            actual = set(
                outputs.get(actual_key, [])
            )

            expected = set(
                reference[expected_key]
            )

            counts["tp"] += len(
                actual & expected
            )

            counts["fp"] += len(
                actual - expected
            )

            counts["fn"] += len(
                expected - actual
            )

    aggregate_scores = {
        key: {
            "mean": round(mean(values), 4),
            "evaluated_examples": len(values),
        }
        for key, values in sorted(
            scores.items()
        )
    }

    return {
        "expected_examples": expected_count,

        "returned_examples": len(rows),

        "missing_examples": (
            expected_count - len(rows)
        ),

        "completed_assessments": completed,

        "completion_rate": (
            completed / expected_count
            if expected_count else None
        ),

        "aggregate_scores": aggregate_scores,

        "blocker_micro_metrics": (
            micro_metrics(**blocker_counts)
        ),

        "condition_micro_metrics": (
            micro_metrics(**condition_counts)
        ),

        "reflection_count": reflection_count,

        "reflection_rate": (
            reflection_count / expected_count
            if expected_count else None
        ),

        "total_specialist_executions": (
            total_specialist_executions
        ),

        "total_tool_calls": total_tool_calls,

        "mean_duration_seconds": (
            round(mean(durations), 3)
            if durations else None
        ),

        "p95_duration_seconds": percentile(
            durations,
            95,
        ),

        "duration_sample_count": len(
            durations
        ),

        "failed_runs": failed_runs,
    }


def collect_results(
    experiment_results,
) -> list[dict]:

    rows = []

    for item in experiment_results:

        run = item["run"]

        example = item["example"]

        outputs = run.outputs or {}

        reference = example.outputs or {}

        feedback = []

        evaluation_results = (
            item.get("evaluation_results")
            or {}
        )

        for result in evaluation_results.get(
            "results",
            [],
        ):

            feedback.append({
                "key": result.key,
                "score": result.score,
                "comment": result.comment,
            })

        # Ensure failed target executions
        # remain represented in quality metrics.

        if run.error:

            existing_keys = {
                entry["key"]
                for entry in feedback
            }

            failure_feedback = (
                deterministic_evaluator(
                    example.inputs,
                    {},
                    reference,
                )
            )

            feedback.extend(
                entry
                for entry in failure_feedback
                if entry["key"] not in existing_keys
            )

        rows.append({
            "release_id": (
                example.inputs["release"]["release_id"]
            ),

            "run_id": str(run.id),

            "example_id": str(example.id),

            "outputs": outputs,

            "reference_outputs": reference,

            "feedback": feedback,

            "error": run.error,
        })

    return rows


def save_report(
    report: dict,
    filename: str,
) -> Path:

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = (
        REPORT_DIRECTORY / filename
    )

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
            "LangSmith release advisor evaluation"
        )
    )

    parser.add_argument(
        "--dataset-file",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--dataset-only",
        action="store_true",
    )

    parser.add_argument(
        "--skip-judge",
        action="store_true",
    )

    parser.add_argument(
        "--limit",
        type=int,
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:

        parser.error(
            "--limit must be positive."
        )

    settings = get_settings()

    client = create_langsmith_client()

    manager = DatasetManager(
        client
    )

    examples = manager.load_examples(
        args.dataset_file
    )

    dataset = manager.create_or_get_dataset(
        base_name=(
            settings.langsmith_dataset_name
        ),
        examples=examples,
    )

    print(
        "\n========== DATASET =========="
    )

    print("Dataset name:", dataset.name)

    print("Dataset ID:", dataset.id)

    print("Examples:", len(examples))

    if args.dataset_only:

        return

    remote_examples = sorted(
        client.list_examples(
            dataset_id=dataset.id
        ),
        key=lambda example: (
            example.inputs["release"]["release_id"]
        ),
    )

    if args.limit:

        remote_examples = (
            remote_examples[:args.limit]
        )

    evaluators = [
        deterministic_evaluator
    ]

    if not args.skip_judge:

        evaluators.append(
            create_judge_evaluator()
        )

    target = create_evaluation_target()

    experiment_prefix = (
        f"release-advisor-v3-baseline-"
        f"{uuid4().hex[:8]}"
    )

    print(
        "\n========== EXPERIMENT =========="
    )

    print(
        "Experiment prefix:",
        experiment_prefix,
    )

    print(
        "Selected examples:",
        len(remote_examples),
    )

    print(
        "LLM judge enabled:",
        not args.skip_judge,
    )

    with release_tracing(client):

        results = client.evaluate(
            target,

            data=remote_examples,

            evaluators=evaluators,

            experiment_prefix=experiment_prefix,

            max_concurrency=(
                settings.evaluation_max_concurrency
            ),

            metadata={
                "phase": 11,
                "workflow_version": "v3-enforced",
                "dataset_split": "development",
                "judge_enabled": not args.skip_judge,
            },
        )

        rows = collect_results(
            results
        )

    summary = summarize(
        rows,
        expected_count=len(remote_examples),
    )

    report = {
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset_name": dataset.name,

        "dataset_id": str(dataset.id),

        "experiment_name": (
            results.experiment_name
        ),

        "workflow_version": "v3-enforced",

        "judge_enabled": not args.skip_judge,

        "summary": summary,

        "results": rows,
    }

    print(
        "\n========== EVALUATION SUMMARY =========="
    )

    print(
        json.dumps(
            summary,
            indent=2,
            default=str,
        )
    )

    path = save_report(
        report,
        f"{experiment_prefix}.json",
    )

    print(
        "\n========== REPORT =========="
    )

    print("Report saved:", path)


if __name__ == "__main__":

    main()
