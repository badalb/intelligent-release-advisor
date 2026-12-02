from time import perf_counter

from app.config import get_settings
from app.models.release_evidence import ReleaseEvidence
from app.graphs.v4_graph import create_v4_graph


def create_v4_evaluation_target():

    settings = get_settings()
    graph = create_v4_graph()

    def evaluate_release(inputs: dict) -> dict:

        release = ReleaseEvidence.model_validate(
            inputs["release"]
        )

        path = (
            settings.releases_path
            / f"{release.release_id}.json"
        )

        local_release = ReleaseEvidence.model_validate_json(
            path.read_text()
        )

        if local_release != release:
            raise ValueError(
                f"Dataset mismatch: {release.release_id}"
            )

        started = perf_counter()

        result = graph.invoke(
            {"release_id": release.release_id},
            config={
                "recursion_limit": settings.max_graph_steps,
                "max_concurrency": 5,
                "metadata": {
                    "release_id": release.release_id,
                    "workflow_version": "v4-optimized",
                    "evaluation_phase": "12",
                },
                "tags": [
                    "release-advisor",
                    "evaluation",
                    "v4",
                ],
            },
        )

        duration = perf_counter() - started

        report = result.get("report")

        completed = (
            result.get("status") == "COMPLETED"
            and report is not None
            and result.get("validation_passed", False)
            and result.get("policy_compliant", False)
        )

        history = result.get("execution_history", {})

        return {
            "release_id": release.release_id,
            "status": result.get("status"),
            "completed": completed,
            "recommendation": (
                report.recommendation.value
                if completed else "WITHHELD"
            ),
            "blocker_ids": sorted(
                item.policy_id
                for item in report.blockers
            ) if completed else [],
            "condition_ids": sorted(
                item.policy_id
                for item in report.conditions
            ) if completed else [],
            "report": (
                report.model_dump(mode="json")
                if completed else None
            ),
            "validation": (
                "VALID" if completed else "FATAL"
            ),
            "policy_compliant": result.get(
                "policy_compliant", False
            ),
            "reflection_attempts": result.get(
                "reflection_attempts", 0
            ),
            "specialist_executions": len(history),
            "tool_calls": sum(
                item.tool_calls
                for item in history.values()
            ),
            "duration_seconds": round(duration, 3),
            "enforcement_errors": result.get(
                "enforcement_errors", []
            ),
        }

    return evaluate_release