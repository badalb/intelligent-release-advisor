
import os
import sqlite3

from contextlib import contextmanager, closing
from pathlib import Path
from collections.abc import Iterator

from langgraph.checkpoint.sqlite import (
    SqliteSaver,
)

from langgraph.checkpoint.serde.jsonplus import (
    JsonPlusSerializer,
)

from langgraph.store.sqlite import (
    SqliteStore,
)

from app.config import get_settings


ALLOWED_MSGPACK_TYPES = [

    # Release evidence models

    ("app.models.release_evidence", "DeploymentEnvironment"),
    ("app.models.release_evidence", "ReleaseDecision"),
    ("app.models.release_evidence", "RiskLevel"),
    ("app.models.release_evidence", "CodeEvidence"),
    ("app.models.release_evidence", "QualityEvidence"),
    ("app.models.release_evidence", "SecurityEvidence"),
    ("app.models.release_evidence", "InfrastructureEvidence"),
    ("app.models.release_evidence", "RollbackEvidence"),
    ("app.models.release_evidence", "ReleaseEvidence"),

    # Release report models

    ("app.models.release_report", "ReleaseFinding"),
    ("app.models.release_report", "ReleaseReport"),

    # Specialist models

    ("app.models.agent_finding", "SpecialistType"),
    ("app.models.agent_finding", "SpecialistReport"),
    ("app.models.specialist_execution", "SpecialistExecution"),

    # Investigation models

    ("app.models.investigation_plan", "SupervisorAction"),
    ("app.models.investigation_plan", "InvestigationTask"),
    ("app.models.investigation_plan", "InvestigationPlan"),

    # Validation models

    ("app.models.validation_result", "ValidationOutcome"),
    ("app.models.validation_result", "ValidationIssue"),
    ("app.models.validation_result", "ValidationResult"),

    # Policy models

    ("app.policies.policy_catalog", "PolicySeverity"),
    ("app.models.policy_evaluation", "PolicyMatch"),
    ("app.models.policy_evaluation", "PolicyEvaluation"),
    ("app.models.policy_evaluation", "DiscrepancyType"),
    ("app.models.policy_evaluation", "PolicyDiscrepancy"),
    ("app.models.policy_evaluation", "ReconciliationResult"),

    # Human approval models

    ("app.models.approval", "ApprovalAction"),
    ("app.models.approval", "ApprovalStatus"),
    ("app.models.approval", "ApprovalRequest"),
    ("app.models.approval", "ApprovalDecision"),
    ("app.models.approval", "ApprovalRecord"),
]


class CheckpointManager:

    def __init__(
        self,
        workflow: str = "investigation",
    ):

        settings = get_settings()

        base_path = Path(
            settings.checkpoint_path
        )

        if workflow == "investigation":

            self.checkpoint_path = base_path

        elif workflow == "approval":

            self.checkpoint_path = (
                base_path.parent
                / "approvals.sqlite"
            )

        else:

            raise ValueError(
                f"Unsupported workflow: {workflow}"
            )

        self.store_path = (
            base_path.parent
            / "release_memory.sqlite"
        )

        self.checkpoint_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

    def create_serializer(self):

        os.environ.setdefault(
            "LANGGRAPH_STRICT_MSGPACK",
            "true",
        )

        return JsonPlusSerializer(
            allowed_msgpack_modules=(
                ALLOWED_MSGPACK_TYPES
            ),
            pickle_fallback=False,
        )

    @contextmanager
    def open(
        self,
    ) -> Iterator[
        tuple[SqliteSaver, SqliteStore]
    ]:

        serializer = self.create_serializer()

        with closing(
            sqlite3.connect(
                str(self.checkpoint_path),
                check_same_thread=False,
            )
        ) as connection:

            checkpointer = SqliteSaver(
                connection,
                serde=serializer,
            )

            with SqliteStore.from_conn_string(
                str(self.store_path)
            ) as store:

                checkpointer.setup()

                store.setup()

                yield checkpointer, store

    def describe(self) -> dict:

        return {
            "checkpoint_database": str(
                self.checkpoint_path
            ),
            "memory_database": str(
                self.store_path
            ),
            "serializer": "JsonPlusSerializer",
            "allowed_application_types": len(
                ALLOWED_MSGPACK_TYPES
            ),
            "pickle_fallback": False,
        }
