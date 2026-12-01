
import argparse
import json
import time

from app.config import get_settings

from app.models.release_evidence import ReleaseEvidence

from app.policies.policy_engine import PolicyEngine

from app.graphs.enforced_graph import (
    create_enforced_graph,
)

from examples.run_parallel import (
    evaluate_policy_coverage,
)


def verify_policy_engine():

    settings = get_settings()

    dataset_path = (
        settings.evaluation_path
        / "release_evaluation_dataset.json"
    )

    dataset = json.loads(
        dataset_path.read_text(
            encoding="utf-8"
        )
    )

    if not dataset:

        raise ValueError(
            "Evaluation dataset is empty"
        )

    engine = PolicyEngine()

    passed = 0

    failures = []

    start = time.perf_counter()

    for example in dataset:

        release = ReleaseEvidence.model_validate(
            example["inputs"]["release"]
        )

        expected = example["outputs"]

        evaluation = engine.evaluate(release)

        actual_blockers = {
            match.policy_id
            for match in evaluation.blockers
        }

        actual_conditions = {
            match.policy_id
            for match in evaluation.conditions
        }

        expected_blockers = set(
            expected["expected_blockers"]
        )

        expected_conditions = set(
            expected["expected_conditions"]
        )

        correct = (
            evaluation.decision.value
            == expected["expected_decision"]
            and actual_blockers == expected_blockers
            and actual_conditions == expected_conditions
        )

        if correct:

            passed += 1

        else:

            failures.append(
                {
                    "release_id": release.release_id,
                    "expected_decision": (
                        expected["expected_decision"]
                    ),
                    "actual_decision": (
                        evaluation.decision.value
                    ),
                    "missing_blockers": sorted(
                        expected_blockers
                        - actual_blockers
                    ),
                    "unexpected_blockers": sorted(
                        actual_blockers
                        - expected_blockers
                    ),
                    "missing_conditions": sorted(
                        expected_conditions
                        - actual_conditions
                    ),
                    "unexpected_conditions": sorted(
                        actual_conditions
                        - expected_conditions
                    ),
                }
            )

    duration = time.perf_counter() - start

    print(
        "\n========== POLICY ENGINE VERIFICATION =========="
    )

    print("Dataset examples:", len(dataset))

    print("Passed:", passed)

    print("Failed:", len(failures))

    print(
        "Exact policy match accuracy:",
        f"{passed / len(dataset):.2%}",
    )

    print(
        "Verification duration:",
        f"{duration * 1000:.2f} ms",
    )

    if failures:

        print(
            json.dumps(
                failures,
                indent=2,
            )
        )

        raise RuntimeError(
            "Deterministic policy engine "
            "verification failed"
        )


def main():

    parser = argparse.ArgumentParser(
        description="Run policy-enforced release advisor"
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--fault",
        choices=[
            "none",
            "missing-policy",
        ],
        default="none",
    )

    parser.add_argument(
        "--engine-only",
        action="store_true",
    )

    args = parser.parse_args()

    if args.max_concurrency < 1:

        parser.error(
            "--max-concurrency must be positive"
        )

    settings = get_settings()

    # Verify the policy engine against
    # all reference examples without LLM calls.

    verify_policy_engine()

    if args.engine_only:

        return

    graph = create_enforced_graph(
        fault=args.fault,
    )

    print("\n========== ENFORCED GRAPH ==========\n")

    print(
        graph.get_graph(
            xray=True
        ).draw_mermaid()
    )

    initial_state = {
        "release_id": args.release_id,
        "reassessment_attempts": 0,
        "reflection_attempts": 0,
        "validation_history": [],
        "reconciliation_history": [],
        "normalization_history": [],
        "enforcement_errors": [],
    }

    config = {
        "recursion_limit": settings.max_graph_steps,
        "max_concurrency": args.max_concurrency,
        "run_name": "release_advisor_enforced",
        "metadata": {
            "release_id": args.release_id,
            "workflow_version": "v3",
            "fault_injection": args.fault,
        },
        "tags": [
            "release-advisor",
            "policy-enforcement",
            "reflection",
            "v3",
        ],
    }

    print("\n========== INVESTIGATION ==========")

    print("Release ID:", args.release_id)

    print("Fault injection:", args.fault)

    print(
        "Reflection budget:",
        settings.max_reflection_attempts,
    )

    start = time.perf_counter()

    result = graph.invoke(
        initial_state,
        config=config,
    )

    duration = time.perf_counter() - start

    evaluation = result.get(
        "policy_evaluation"
    )

    if evaluation:

        print(
            "\n========== DETERMINISTIC POLICY EVALUATION =========="
        )

        print(
            evaluation.model_dump_json(
                indent=2
            )
        )

    corrections = result.get(
        "normalization_history",
        [],
    )

    print(
        "\n========== DETERMINISTIC NORMALIZATION =========="
    )

    if corrections:

        for correction in corrections:

            print(correction)

    else:

        print("No normalization required")

    reconciliations = result.get(
        "reconciliation_history",
        [],
    )

    print(
        "\n========== RECONCILIATION HISTORY =========="
    )

    for index, reconciliation in enumerate(
        reconciliations,
        start=1,
    ):

        print(
            f"\nReconciliation pass: {index}"
        )

        print(
            reconciliation.model_dump_json(
                indent=2
            )
        )

    validation = result.get(
        "validation_result"
    )

    if validation:

        print(
            "\n========== FINAL VALIDATION =========="
        )

        print(
            validation.model_dump_json(
                indent=2
            )
        )

    status = result["status"]

    report = result.get("report")

    accepted = (
        status == "COMPLETED"
        and report is not None
    )

    if accepted:

        print(
            "\n========== ENFORCED RELEASE REPORT =========="
        )

        print(
            report.model_dump_json(
                indent=2
            )
        )

        print(
            "\n========== POLICY EVALUATION =========="
        )

        evaluate_policy_coverage(
            args.release_id,
            report,
        )

    else:

        print(
            "\nReport withheld: "
            "policy enforcement did not complete."
        )

    history = result.get(
        "execution_history",
        {},
    )

    reconciliation = result.get(
        "reconciliation"
    )

    print(
        "\n========== EXECUTION SUMMARY =========="
    )

    print("Status:", status)

    print(
        "Recommendation:",
        report.recommendation.value
        if accepted
        else "WITHHELD",
    )

    print(
        "Deterministic decision:",
        evaluation.decision.value
        if evaluation
        else "UNAVAILABLE",
    )

    print(
        "Policies evaluated:",
        evaluation.evaluated_policy_count
        if evaluation
        else 0,
    )

    print(
        "Policy reconciliation compliant:",
        reconciliation.compliant
        if reconciliation
        else False,
    )

    print(
        "Reconciliation passes:",
        len(reconciliations),
    )

    print(
        "Deterministic corrections:",
        len(corrections),
    )

    print(
        "Reflection attempts:",
        result.get("reflection_attempts", 0),
    )

    print(
        "Unique specialists:",
        len(
            result.get("specialist_results", {})
        ),
    )

    print(
        "Total specialist executions:",
        len(history),
    )

    print(
        "Total tool calls:",
        sum(
            execution.tool_calls
            for execution in history.values()
        ),
    )

    print(
        "Final validation:",
        validation.outcome.value
        if validation
        else "NOT_EXECUTED",
    )

    print(
        "Enforcement errors:",
        result.get("enforcement_errors", []),
    )

    print(
        "End-to-end duration:",
        f"{duration:.2f}s",
    )


if __name__ == "__main__":

    main()
