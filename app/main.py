from time import perf_counter

from fastapi import FastAPI, HTTPException

from app.config import get_settings
from app.graphs.v4_graph import create_v4_graph
from app.models.release_evidence import ReleaseEvidence
from app.observability.tracing import (
    create_langsmith_client,
    release_tracing,
)


app = FastAPI(
    title="Intelligent Software Release Advisor",
    version="4.0.0",
)

settings = get_settings()
graph = create_v4_graph()
client = create_langsmith_client()


@app.get("/health")
def health():

    return {"status": "UP"}


@app.get("/api/releases")
def list_releases():

    releases = []

    for path in sorted(
        settings.releases_path.glob("REL-*.json")
    ):

        release = ReleaseEvidence.model_validate_json(
            path.read_text()
        )

        releases.append({
            "release_id": release.release_id,
            "service_name": release.service_name,
            "version": release.version,
        })

    return releases


@app.post("/api/releases/{release_id}/assess")
def assess_release(release_id: str):

    if (
        len(release_id) != 7
        or not release_id.startswith("REL-")
        or not release_id[4:].isdigit()
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid release ID.",
        )

    path = (
        settings.releases_path
        / f"{release_id}.json"
    )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Release not found.",
        )

    started = perf_counter()

    with release_tracing(client):

        result = graph.invoke(
            {"release_id": release_id},
            config={
                "max_concurrency": 5,
                "recursion_limit": settings.max_graph_steps,
                "metadata": {
                    "release_id": release_id,
                    "workflow_version": "v4-optimized",
                    "source": "api",
                },
                "tags": ["release-advisor", "v4", "api"],
            },
        )

    report = result.get("report")
    history = result.get("execution_history", {})

    completed = (
        result.get("status") == "COMPLETED"
        and result.get("validation_passed", False)
        and result.get("policy_compliant", False)
        and report is not None
    )

    return {
        "release_id": release_id,
        "status": result.get("status"),
        "completed": completed,
        "report": (
            report.model_dump(mode="json")
            if completed else None
        ),
        "metrics": {
            "duration_seconds": round(
                perf_counter() - started, 3
            ),
            "specialist_executions": len(history),
            "reflection_attempts": result.get(
                "reflection_attempts", 0
            ),
            "tool_calls": sum(
                item.tool_calls
                for item in history.values()
            ),
            "policy_compliant": result.get(
                "policy_compliant", False
            ),
            "validation_passed": result.get(
                "validation_passed", False
            ),
        },
        "errors": result.get(
            "enforcement_errors", []
        ),
    }