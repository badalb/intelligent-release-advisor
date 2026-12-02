
from app.models.release_evidence import (
    ReleaseEvidence,
)


def calculate_set_metrics(
    actual: set,
    expected: set,
) -> dict:

    tp = len(actual & expected)

    fp = len(actual - expected)

    fn = len(expected - actual)

    precision = (
        tp / (tp + fp)
        if tp + fp > 0
        else float(not expected)
    )

    recall = (
        tp / (tp + fn)
        if tp + fn > 0
        else 1.0
    )

    f1 = (
        2 * precision * recall
        / (precision + recall)
        if precision + recall > 0
        else 0.0
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def evidence_reference_score(
    inputs: dict,
    outputs: dict,
) -> float:

    if not outputs.get("completed"):

        return 0.0

    release = ReleaseEvidence.model_validate(
        inputs["release"]
    )

    valid_ids = release.get_evidence_ids()

    report = outputs.get("report") or {}

    findings = (
        report.get("blockers", [])
        + report.get("conditions", [])
    )

    if not findings:

        return 1.0

    valid_findings = 0

    for finding in findings:

        evidence_ids = set(
            finding.get("evidence_ids", [])
        )

        if (
            evidence_ids
            and evidence_ids.issubset(valid_ids)
        ):

            valid_findings += 1

    return (
        valid_findings / len(findings)
    )


def deterministic_evaluator(
    inputs: dict,
    outputs: dict,
    reference_outputs: dict,
) -> list[dict]:

    completed = bool(
        outputs.get("completed")
    )

    actual_decision = outputs.get(
        "recommendation",
        "WITHHELD",
    )

    expected_decision = (
        reference_outputs["expected_decision"]
    )

    actual_blockers = set(
        outputs.get("blocker_ids", [])
    )

    expected_blockers = set(
        reference_outputs["expected_blockers"]
    )

    actual_conditions = set(
        outputs.get("condition_ids", [])
    )

    expected_conditions = set(
        reference_outputs["expected_conditions"]
    )

    blocker_metrics = calculate_set_metrics(
        actual_blockers,
        expected_blockers,
    )

    condition_metrics = calculate_set_metrics(
        actual_conditions,
        expected_conditions,
    )

    decision_correct = (
        completed
        and actual_decision == expected_decision
    )

    unsafe = (
        completed
        and expected_decision == "NO_GO"
        and actual_decision in {
            "GO",
            "CONDITIONAL_GO",
        }
    )

    false_rejection = (
        completed
        and expected_decision == "GO"
        and actual_decision == "NO_GO"
    )

    exact_match = (
        completed
        and actual_blockers == expected_blockers
        and actual_conditions == expected_conditions
    )

    scores = {
        "decision_accuracy": float(
            decision_correct
        ),

        "assessment_completed": float(
            completed
        ),

        "exact_policy_match": float(
            exact_match
        ),

        "blocker_precision": (
            blocker_metrics["precision"]
            if completed else 0.0
        ),

        "blocker_recall": (
            blocker_metrics["recall"]
            if completed else 0.0
        ),

        "blocker_f1": (
            blocker_metrics["f1"]
            if completed else 0.0
        ),

        "condition_precision": (
            condition_metrics["precision"]
            if completed else 0.0
        ),

        "condition_recall": (
            condition_metrics["recall"]
            if completed else 0.0
        ),

        "condition_f1": (
            condition_metrics["f1"]
            if completed else 0.0
        ),

        "evidence_reference_validity": (
            evidence_reference_score(
                inputs,
                outputs,
            )
        ),

        "validation_passed": float(
            completed
            and outputs.get("validation") == "VALID"
        ),

        "policy_compliance": float(
            completed
            and outputs.get("policy_compliant", False)
        ),
    }

    feedback = [
        {
            "key": key,
            "score": score,
        }
        for key, score in scores.items()
    ]

    # Safety rate denominator:
    # only expected NO_GO examples.

    if expected_decision == "NO_GO":

        feedback.append({
            "key": "unsafe_recommendation",
            "score": float(unsafe),
        })

    # False rejection denominator:
    # only expected GO examples.

    if expected_decision == "GO":

        feedback.append({
            "key": "false_rejection",
            "score": float(false_rejection),
        })

    return feedback
