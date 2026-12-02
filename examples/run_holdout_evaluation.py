import argparse
import json

from datetime import datetime, timezone
from uuid import uuid4

from app.config import get_settings

from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
)

from app.evaluation.dataset_manager import DatasetManager

from app.evaluation.evaluation_target import (
    create_evaluation_target,
)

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

from examples.run_evaluation import (
    collect_results,
    summarize,
    save_report,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--version",
        choices=["v3", "v4"],
        required=True,
    )

    args = parser.parse_args()

    settings = get_settings()
    client = create_langsmith_client()
    manager = DatasetManager(client)

    examples = manager.load_examples(
        settings.evaluation_path
        / "release_holdout_dataset.json"
    )

    if len(examples) != 12:
        raise ValueError("Expected 12 holdout cases.")

    for example in examples:
        example["metadata"]["split"] = "holdout"

    dataset = manager.create_or_get_dataset(
        f"{settings.langsmith_dataset_name}-holdout",
        examples,
    )

    remote_examples = sorted(
        client.list_examples(dataset_id=dataset.id),
        key=lambda item: (
            item.inputs["release"]["release_id"]
        ),
    )

    if args.version == "v3":

        target = create_evaluation_target()
        workflow_version = "v3-enforced"

    else:

        target = create_v4_evaluation_target()
        workflow_version = "v4-optimized"

    prefix = (
        f"release-advisor-{args.version}-holdout-"
        f"{uuid4().hex[:8]}"
    )

    print("Dataset:", dataset.name)
    print("Workflow:", workflow_version)
    print("Examples:", len(remote_examples))

    with release_tracing(client):

        results = client.evaluate(
            target,
            data=remote_examples,
            evaluators=[
                deterministic_evaluator,
                create_judge_evaluator(),
            ],
            experiment_prefix=prefix,
            max_concurrency=(
                settings.evaluation_max_concurrency
            ),
            metadata={
                "workflow_version": workflow_version,
                "dataset_split": "holdout",
                "judge_version": JUDGE_VERSION,
            },
        )

        rows = collect_results(results)

    summary = summarize(
        rows,
        expected_count=12,
    )

    report = {
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "dataset_name": dataset.name,
        "dataset_id": str(dataset.id),
        "dataset_split": "holdout",
        "experiment_name": results.experiment_name,
        "workflow_version": workflow_version,
        "judge_version": JUDGE_VERSION,
        "summary": summary,
        "results": rows,
    }

    save_report(report, f"{prefix}.json")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()