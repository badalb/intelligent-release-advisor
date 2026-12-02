
from contextlib import contextmanager

from langsmith import (
    Client,
    tracing_context,
)

from app.config import get_settings


def create_langsmith_client() -> Client:

    settings = get_settings()

    if not settings.langsmith_api_key:

        raise ValueError(
            "LANGSMITH_API_KEY is missing."
        )

    return Client(
        api_key=settings.langsmith_api_key,
        api_url=settings.langsmith_endpoint,
        workspace_id=(
            settings.langsmith_workspace_id
            or None
        ),
    )


@contextmanager
def release_tracing(client: Client):

    settings = get_settings()

    with tracing_context(
        enabled=True,
        client=client,
        project_name=settings.langsmith_project,
    ):

        yield


def build_trace_config(
    release_id: str,
    experiment_id: str,
    fault: str,
    run_id,
) -> dict:

    settings = get_settings()

    return {
        "run_id": run_id,

        "run_name": (
            f"release_observability_{fault}"
        ),

        "recursion_limit": (
            settings.max_graph_steps
        ),

        "max_concurrency": 5,

        "metadata": {
            "release_id": release_id,
            "experiment_id": experiment_id,
            "workflow_version": "v3-observed",
            "fault_injection": fault,
            "phase": 10,
        },

        "tags": [
            "release-advisor",
            "observability",
            "phase-10",
            fault,
        ],
    }
