import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.config import get_settings

from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
)

from app.evaluation.dataset_manager import DatasetManager

from app.evaluation.v4_evaluation_target import (
    create_v4_evaluation_target,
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


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset-file",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    settings = get_settings()

    client = create_langsmith_client()

    manager = DatasetManager(client)

    examples = manager.load_examples(
        args.dataset_file
    )

    dataset = manager.create_or_get_dataset(
        settings.langsmith_dataset_name,
        examples,
    )

    remote_examples = sorted(
        client.list_examples(dataset_id=dataset.id),
        key=lambda item: (
            item.inputs["release"]["release_id"]
        ),
    )

    if len(remote_examples) != 30:
        raise ValueError(
            "Expected 30 development examples."
        )

    experiment_prefix = (
        f"release-advisor-v4-optimized-"
        f"{uuid4().hex[:8]}"
    )

    print("Dataset:", dataset.name)
    print("Examples:", len(remote_examples))
    print("Judge:", JUDGE_VERSION)
    print("Experiment:", experiment_prefix)

    target = create_v4_evaluation_target()

    judge = create_judge_evaluator()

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
                "evaluation_phase": "12",
                "workflow_version": "v4-optimized",
                "dataset_split": "development",
                "judge_version": JUDGE_VERSION,
            },
        )

        rows = collect_results(results)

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
        "experiment_name": results.experiment_name,
        "workflow_version": "v4-optimized",
        "judge_version": JUDGE_VERSION,
        "judge_enabled": True,
        "summary": summary,
        "results": rows,
    }

    save_report(
        report,
        f"{experiment_prefix}.json",
    )

    print("\n========== V4 EVALUATION ==========")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()