from time import perf_counter, time

from langgraph.types import Send
from langchain_core.runnables import RunnableConfig

from app.config import get_settings
from app.models.release_evidence import ReleaseEvidence
from app.models.agent_finding import SpecialistType
from app.models.specialist_execution import (
    SpecialistExecution,
)
from app.agents.optimized_specialist_agent import (
    OptimizedSpecialistAgent,
)
from app.state.optimized_state import (
    OptimizedState,
    OptimizedWorkerState,
)


def load_evidence(state: OptimizedState) -> dict:

    release_id = state["release_id"]

    if (
        len(release_id) != 7
        or not release_id.startswith("REL-")
        or not release_id[4:].isdigit()
    ):
        raise ValueError("Invalid release ID.")

    path = (
        get_settings().releases_path
        / f"{release_id}.json"
    )

    release = ReleaseEvidence.model_validate_json(
        path.read_text(encoding="utf-8")
    )

    if release.release_id != release_id:
        raise ValueError("Release ID mismatch.")

    return {"release": release}


def dispatch_specialists(
    state: OptimizedState,
) -> list[Send]:

    return [
        Send(
            "specialist_worker",
            {
                "release": state["release"],
                "specialist": specialist,
            },
        )
        for specialist in SpecialistType
    ]


def execute_specialist(
    state: OptimizedWorkerState,
    config: RunnableConfig,
) -> dict:

    release = state["release"]
    specialist = state["specialist"]

    started_at = time()
    started = perf_counter()

    worker_config = {
        **config,
        "run_name": (
            f"optimized_{specialist.value.lower()}"
        ),
        "metadata": {
            **config.get("metadata", {}),
            "release_id": release.release_id,
            "specialist": specialist.value,
            "investigation_round": 1,
            "workflow_version": "v4-optimized",
        },
    }

    report = OptimizedSpecialistAgent().analyze(
        release=release,
        specialist=specialist,
        config=worker_config,
    )

    execution = SpecialistExecution(
        specialist=specialist,
        report=report,
        duration_seconds=round(
            perf_counter() - started, 3
        ),
        tool_calls=0,
        successful_tool_calls=0,
        started_at=started_at,
        completed_at=time(),
    )

    return {
        "specialist_results": {
            specialist.value: report
        },
        "execution_history": {
            f"1:{specialist.value}": execution
        },
    }


def verify_specialist_coverage(
    state: OptimizedState,
) -> dict:

    expected = {
        specialist.value
        for specialist in SpecialistType
    }

    actual = set(state["specialist_results"])

    if actual != expected:
        raise ValueError(
            f"Specialist coverage mismatch: "
            f"expected={expected}, actual={actual}"
        )

    return {}