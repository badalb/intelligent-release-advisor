
from time import perf_counter

from app.config import get_settings

from app.models.release_evidence import (
    ReleaseEvidence,
)

from app.graphs.enforced_graph import (
    create_enforced_graph,
)


def create_evaluation_target():

    settings = get_settings()

    graph = create_enforced_graph()

    def evaluate_release(
        inputs: dict,
    ) -> dict:

        release = ReleaseEvidence.model_validate(
            inputs["release"]
        )

        # The existing graph loads evidence
        # using the release ID.
        #
        # Verify that the local evidence is
        # identical to the dataset evidence.

        path = (
            settings.releases_path
            / f"{release.release_id}.json"
        )

        local_release = (
            ReleaseEvidence.model_validate_json(
                path.read_text(
                    encoding="utf-8"
                )
            )
        )

        if local_release != release:

            raise ValueError(
                "Dataset evidence differs from "
                f"local evidence: {release.release_id}"
            )

        initial_state = {
            "release_id": release.release_id,
            "reassessment_attempts": 0,
            "reflection_attempts": 0,
            "validation_history": [],
            "reconciliation_history": [],
            "normalization_history": [],
            "enforcement_errors": [],
        }

        start = perf_counter()

        result = graph.invoke(
            initial_state,
            config={
                "recursion_limit": (
                    settings.max_graph_steps
                ),

                "max_concurrency": 5,

                "metadata": {
                    "release_id": release.release_id,
                    "workflow_version": "v3-enforced",
                    "evaluation_phase": 11,
                },

                "tags": [
                    "release-advisor",
                    "evaluation",
                    "baseline",
                    "v3",
                ],
            },
        )

        duration = (
            perf_counter() - start
        )

        report = result.get("report")

        completed = (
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
            "release_id": release.release_id,

            "status": result.get("status"),

            "completed": completed,

            "recommendation": (
                report.recommendation.value
                if completed
                else "WITHHELD"
            ),

            "blocker_ids": (
                sorted(
                    item.policy_id
                    for item in report.blockers
                )
                if completed
                else []
            ),

            "condition_ids": (
                sorted(
                    item.policy_id
                    for item in report.conditions
                )
                if completed
                else []
            ),

            "report": (
                report.model_dump(mode="json")
                if completed
                else None
            ),

            "validation": (
                validation.outcome.value
                if validation
                else None
            ),

            "policy_compliant": (
                reconciliation.compliant
                if reconciliation
                else False
            ),

            "reflection_attempts": result.get(
                "reflection_attempts",
                0,
            ),

            "specialist_executions": len(
                executions
            ),

            "tool_calls": sum(
                execution.tool_calls
                for execution in executions.values()
            ),

            "duration_seconds": round(
                duration,
                3,
            ),

            "enforcement_errors": result.get(
                "enforcement_errors",
                [],
            ),
        }

    return evaluate_release
