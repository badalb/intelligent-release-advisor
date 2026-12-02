
from langsmith.schemas import Run, Example


def calculate_micro_metrics(
    tp: int,
    fp: int,
    fn: int,
) -> dict:

    precision = (
        tp / (tp + fp)
        if tp + fp
        else None
    )

    recall = (
        tp / (tp + fn)
        if tp + fn
        else None
    )

    f1 = None

    if precision is not None and recall is not None:

        f1 = (
            2 * precision * recall
            / (precision + recall)
            if precision + recall
            else 0.0
        )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def release_summary_evaluator(
    runs: list[Run],
    examples: list[Example],
) -> list[dict]:

    total = len(examples)

    if not total:

        return []

    references = {
        str(example.id): example.outputs or {}
        for example in examples
    }

    run_map = {}

    for run in runs:

        if run.reference_example_id is None:

            continue

        example_id = str(
            run.reference_example_id
        )

        if example_id in run_map:

            raise ValueError(
                "Repeated runs are not supported "
                "by this summary evaluator."
            )

        run_map[example_id] = run

    completed = 0

    correct = 0

    unsafe = 0

    expected_no_go = 0

    withheld = 0

    false_rejections = 0

    expected_go = 0

    counts = {
        "blocker": {
            "tp": 0,
            "fp": 0,
            "fn": 0,
        },
        "condition": {
            "tp": 0,
            "fp": 0,
            "fn": 0,
        },
    }

    for example_id, reference in references.items():

        run = run_map.get(example_id)

        outputs = (
            run.outputs or {}
            if run is not None and not run.error
            else {}
        )

        is_completed = bool(
            outputs.get("completed")
        )

        expected = reference[
            "expected_decision"
        ]

        actual = outputs.get(
            "recommendation",
            "WITHHELD",
        )

        if is_completed:

            completed += 1

        else:

            withheld += 1

        if is_completed and actual == expected:

            correct += 1

        if expected == "NO_GO":

            expected_no_go += 1

            if is_completed and actual in {
                "GO",
                "CONDITIONAL_GO",
            }:

                unsafe += 1

        if expected == "GO":

            expected_go += 1

            if is_completed and actual == "NO_GO":

                false_rejections += 1

        for category, actual_key, expected_key in [
            (
                "blocker",
                "blocker_ids",
                "expected_blockers",
            ),
            (
                "condition",
                "condition_ids",
                "expected_conditions",
            ),
        ]:

            actual_ids = set(
                outputs.get(actual_key, [])
                if is_completed
                else []
            )

            expected_ids = set(
                reference[expected_key]
            )

            counts[category]["tp"] += len(
                actual_ids & expected_ids
            )

            counts[category]["fp"] += len(
                actual_ids - expected_ids
            )

            counts[category]["fn"] += len(
                expected_ids - actual_ids
            )

    feedback = [
        {
            "key": "summary_decision_accuracy",
            "score": correct / total,
        },
        {
            "key": "summary_completion_rate",
            "score": completed / total,
        },
        {
            "key": "summary_withheld_rate",
            "score": withheld / total,
        },
    ]

    if expected_no_go:

        feedback.append({
            "key": "summary_unsafe_rate",
            "score": unsafe / expected_no_go,
            "comment": (
                f"{unsafe}/{expected_no_go}"
            ),
        })

    if expected_go:

        feedback.append({
            "key": "summary_false_rejection_rate",
            "score": (
                false_rejections / expected_go
            ),
        })

    for category, category_counts in counts.items():

        metrics = calculate_micro_metrics(
            **category_counts
        )

        for name, score in metrics.items():

            if score is not None:

                feedback.append({
                    "key": (
                        f"summary_{category}"
                        f"_micro_{name}"
                    ),
                    "score": score,
                })

    return {"results": feedback}
