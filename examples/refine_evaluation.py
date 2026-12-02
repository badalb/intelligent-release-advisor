
import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from uuid import uuid4

from app.config import get_settings

from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
)

from app.evaluation.dataset_manager import (
    DatasetManager,
)

from app.evaluation.deterministic_evaluators import (
    deterministic_evaluator,
)

from app.evaluation.judge_evaluator import (
    create_judge_evaluator,
    JUDGE_VERSION,
)

from app.evaluation.summary_evaluators import (
    release_summary_evaluator,
)

from examples.run_evaluation import (
    collect_results,
    summarize,
    save_report,
)


def load_baseline(path: Path) -> dict:

    baseline = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    if baseline.get("workflow_version") != "v3-enforced":

        raise ValueError(
            "Expected a V3 enforced baseline report."
        )

    rows = baseline.get("results", [])

    if not rows:

        raise ValueError(
            "Baseline contains no results."
        )

    release_ids = [
        row["release_id"]
        for row in rows
    ]

    if len(release_ids) != len(set(release_ids)):

        raise ValueError(
            "Duplicate baseline release IDs."
        )

    if any(
        row.get("error")
        or not row["outputs"].get("completed")
        for row in rows
    ):

        raise ValueError(
            "Baseline contains failed or "
            "incomplete assessments."
        )

    return baseline


def validate_baseline(
    baseline: dict,
    dataset,
    remote_examples,
    local_examples,
):

    if str(dataset.id) != baseline["dataset_id"]:

        raise ValueError(
            "Baseline dataset ID mismatch."
        )

    cached_rows = {
        row["release_id"]: row
        for row in baseline["results"]
    }

    remote_map = {
        example.inputs["release"]["release_id"]: example
        for example in remote_examples
    }

    local_map = {
        example["inputs"]["release"]["release_id"]: example
        for example in local_examples
    }

    if not (
        set(cached_rows)
        == set(remote_map)
        == set(local_map)
    ):

        raise ValueError(
            "Baseline and dataset examples differ."
        )

    for release_id, row in cached_rows.items():

        remote = remote_map[release_id]

        local = local_map[release_id]

        if str(remote.id) != row["example_id"]:

            raise ValueError(
                f"Example ID mismatch: {release_id}"
            )

        if remote.outputs != row["reference_outputs"]:

            raise ValueError(
                f"Reference mismatch: {release_id}"
            )

        if remote.inputs != local["inputs"]:

            raise ValueError(
                f"Evidence mismatch: {release_id}"
            )

    return cached_rows, remote_map


def create_cached_target(
    cached_rows: dict,
    remote_map: dict,
):

    def cached_target(inputs: dict) -> dict:

        release_id = inputs["release"]["release_id"]

        if release_id not in cached_rows:

            raise ValueError(
                f"Unknown cached release: {release_id}"
            )

        if inputs != remote_map[release_id].inputs:

            raise ValueError(
                f"Cached input mismatch: {release_id}"
            )

        # Reuse the original workflow output.
        # No release graph is invoked.

        return json.loads(
            json.dumps(
                cached_rows[release_id]["outputs"]
            )
        )

    return cached_target


def get_score(
    row: dict,
    key: str,
):

    for feedback in row.get("feedback", []):

        if feedback["key"] == key:

            return feedback.get("score")

    return None


def compare_judges(
    original_rows: list[dict],
    refined_rows: list[dict],
) -> dict:

    original_map = {
        row["release_id"]: row
        for row in original_rows
    }

    refined_map = {
        row["release_id"]: row
        for row in refined_rows
    }

    metrics = [
        "judge_groundedness",
        "judge_explanation_quality",
        "judge_remediation_quality",
        "judge_business_clarity",
    ]

    comparison = {}

    for metric in metrics:

        pairs = []

        for release_id in original_map:

            if release_id not in refined_map:

                continue

            old = get_score(
                original_map[release_id],
                metric,
            )

            new = get_score(
                refined_map[release_id],
                metric,
            )

            if old is not None and new is not None:

                pairs.append(
                    (float(old), float(new))
                )

        if not pairs:

            continue

        old_mean = mean(
            old for old, new in pairs
        )

        new_mean = mean(
            new for old, new in pairs
        )

        comparison[metric] = {
            "original_mean": round(
                old_mean, 4
            ),
            "refined_mean": round(
                new_mean, 4
            ),
            "difference": round(
                new_mean - old_mean, 4
            ),
            "paired_examples": len(pairs),
            "higher_scores": sum(
                new > old
                for old, new in pairs
            ),
            "lower_scores": sum(
                new < old
                for old, new in pairs
            ),
            "unchanged_scores": sum(
                new == old
                for old, new in pairs
            ),
        }

    return comparison


def collect_narrative_issues(
    rows: list[dict],
) -> dict:

    unsupported_claims = []

    explanation_weaknesses = []

    for row in rows:

        release_id = row["release_id"]

        for feedback in row["feedback"]:

            comment = feedback.get("comment")

            if not comment:

                continue

            if feedback["key"] not in {
                "judge_groundedness",
                "judge_explanation_quality",
            }:

                continue

            try:

                details = json.loads(comment)

            except (
                TypeError,
                json.JSONDecodeError,
            ):

                continue

            if feedback["key"] == "judge_groundedness":

                claims = details.get(
                    "unsupported_claims",
                    [],
                )

                if claims:

                    unsupported_claims.append({
                        "release_id": release_id,
                        "score": feedback["score"],
                        "claims": claims,
                    })

            if feedback["key"] == "judge_explanation_quality":

                weaknesses = details.get(
                    "weaknesses",
                    [],
                )

                if weaknesses:

                    explanation_weaknesses.append({
                        "release_id": release_id,
                        "score": feedback["score"],
                        "weaknesses": weaknesses,
                    })

    return {
        "cases_with_unsupported_claims": len(
            unsupported_claims
        ),
        "total_unsupported_claims": sum(
            len(item["claims"])
            for item in unsupported_claims
        ),
        "unsupported_claims": (
            unsupported_claims
        ),
        "cases_with_explanation_weaknesses": len(
            explanation_weaknesses
        ),
        "explanation_weaknesses": (
            explanation_weaknesses
        ),
    }


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Refine existing release evaluation "
            "without rerunning investigations."
        )
    )

    parser.add_argument(
        "--baseline-report",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--dataset-file",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    settings = get_settings()

    baseline = load_baseline(
        args.baseline_report
    )

    client = create_langsmith_client()

    manager = DatasetManager(client)

    local_examples = manager.load_examples(
        args.dataset_file
    )

    dataset = client.read_dataset(
        dataset_name=baseline["dataset_name"]
    )

    remote_examples = sorted(
        client.list_examples(
            dataset_id=dataset.id
        ),
        key=lambda example: (
            example.inputs["release"]["release_id"]
        ),
    )

    cached_rows, remote_map = validate_baseline(
        baseline,
        dataset,
        remote_examples,
        local_examples,
    )

    target = create_cached_target(
        cached_rows,
        remote_map,
    )

    judge = create_judge_evaluator()

    experiment_prefix = (
        f"release-advisor-v3-rejudged-"
        f"{uuid4().hex[:8]}"
    )

    print(
        "\n========== REFINEMENT =========="
    )

    print(
        "Original experiment:",
        baseline["experiment_name"],
    )

    print(
        "Dataset:",
        dataset.name,
    )

    print(
        "Cached assessments:",
        len(cached_rows),
    )

    print(
        "Judge version:",
        JUDGE_VERSION,
    )

    print(
        "Investigation executions: 0"
    )

    print(
        "Expected judge invocations:",
        len(cached_rows),
    )

    with release_tracing(client):

        results = client.evaluate(
            target,
            data=remote_examples,
            evaluators=[
                deterministic_evaluator,
                judge,
            ],
            summary_evaluators=[
                release_summary_evaluator,
            ],
            experiment_prefix=experiment_prefix,
            max_concurrency=(
                settings.evaluation_max_concurrency
            ),
            metadata={
                "phase": "11-refinement",
                "workflow_version": "v3-enforced",
                "judge_version": JUDGE_VERSION,
                "cached_predictions": True,
                "source_experiment": (
                    baseline["experiment_name"]
                ),
            },
        )

        rows = collect_results(results)

    summary = summarize(
        rows,
        expected_count=len(remote_examples),
    )

    # Cached workflow durations belong to
    # the original experiment, not this run.

    summary["duration_source"] = (
        "original_v3_workflow"
    )

    comparison = compare_judges(
        baseline["results"],
        rows,
    )

    issues = collect_narrative_issues(
        rows
    )

    output_matches = (
        len(rows) == len(cached_rows)
        and len({
            row["release_id"]
            for row in rows
        }) == len(cached_rows)
        and all(
            row["release_id"] in cached_rows
            and row["outputs"] == cached_rows[
                row["release_id"]
            ]["outputs"]
            for row in rows
        )
    )

    required_judge_metrics = [
        "judge_groundedness",
        "judge_explanation_quality",
        "judge_remediation_quality",
        "judge_business_clarity",
        "judge_unsupported_claim_count",
        "judge_has_unsupported_claims",
    ]

    judge_coverage_complete = all(
        summary["aggregate_scores"]
        .get(metric, {})
        .get("evaluated_examples", 0)
        == len(remote_examples)
        for metric in required_judge_metrics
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
        "source_experiment": (
            baseline["experiment_name"]
        ),
        "workflow_version": "v3-enforced",
        "judge_version": JUDGE_VERSION,
        "cached_predictions": True,
        "original_outputs_preserved": (
            output_matches
        ),
        "judge_coverage_complete": (
            judge_coverage_complete
        ),
        "summary": summary,
        "judge_comparison": comparison,
        "narrative_issues": issues,
        "results": rows,
    }

    print(
        "\n========== JUDGE COMPARISON =========="
    )

    print(
        json.dumps(
            comparison,
            indent=2,
        )
    )

    print(
        "\n========== NARRATIVE ISSUES =========="
    )

    print(
        json.dumps(
            issues,
            indent=2,
        )
    )

    print(
        "\n========== EVALUATION SUMMARY =========="
    )

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    path = save_report(
        report,
        f"{experiment_prefix}.json",
    )

    print(
        "\n========== VERIFICATION =========="
    )

    print(
        "Original outputs preserved:",
        output_matches,
    )

    print(
        "Judge coverage complete:",
        judge_coverage_complete,
    )

    print(
        "Report saved:",
        path,
    )

    if not output_matches or not judge_coverage_complete:

        raise SystemExit(2)


if __name__ == "__main__":

    main()
