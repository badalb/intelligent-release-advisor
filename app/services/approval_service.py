
from uuid import uuid4

from langgraph.types import Command

from app.config import get_settings

from app.graphs.approval_graph import (
    create_approval_graph,
)

from app.models.approval import (
    ApprovalDecision,
    ApprovalStatus,
)

from app.nodes.approval_nodes import (
    validate_human_decision,
)

from app.persistence.release_memory import (
    ReleaseMemory,
)


class ApprovalService:

    TERMINAL_STATUSES = {
        ApprovalStatus.APPROVED,
        ApprovalStatus.CONDITIONALLY_APPROVED,
        ApprovalStatus.REJECTED,
        ApprovalStatus.BLOCKED,
        ApprovalStatus.ESCALATED,
    }

    def __init__(
        self,
        checkpointer,
        store,
    ):

        self.settings = get_settings()

        self.memory = ReleaseMemory(store)

        self.graph = create_approval_graph(
            checkpointer=checkpointer,
            store=store,
        )

    def create_config(
        self,
        thread_id: str,
    ) -> dict:

        return {
            "configurable": {
                "thread_id": thread_id,
            },
            "recursion_limit": (
                self.settings.max_graph_steps
            ),
            "max_concurrency": 5,
            "run_name": (
                "release_advisor_approval"
            ),
            "metadata": {
                "investigation_thread_id": (
                    thread_id
                ),
                "workflow_version": (
                    "v4-approval"
                ),
            },
            "tags": [
                "release-advisor",
                "human-in-the-loop",
                "v4",
            ],
        }

    def start(
        self,
        release_id: str,
        thread_id: str | None = None,
    ):

        thread_id = thread_id or (
            f"approval-{release_id.lower()}-"
            f"{uuid4().hex[:12]}"
        )

        config = self.create_config(
            thread_id
        )

        existing = self.graph.get_state(
            config
        )

        if existing.values or existing.created_at:

            raise ValueError(
                f"Thread already exists: "
                f"{thread_id}"
            )

        initial_state = {
            "release_id": release_id,
            "reassessment_attempts": 0,
            "reflection_attempts": 0,
            "validation_history": [],
            "reconciliation_history": [],
            "normalization_history": [],
            "enforcement_errors": [],
            "approval_errors": [],
            "approval_status": (
                ApprovalStatus.NOT_STARTED
            ),
        }

        self.graph.invoke(
            initial_state,
            config=config,
            durability="sync",
        )

        snapshot = self.inspect(
            thread_id
        )

        self.publish_memory(
            thread_id,
            snapshot,
        )

        return thread_id, snapshot

    def inspect(
        self,
        thread_id: str,
    ):

        snapshot = self.graph.get_state(
            self.create_config(thread_id)
        )

        if (
            not snapshot.values
            and not snapshot.created_at
        ):

            raise ValueError(
                f"Unknown thread: {thread_id}"
            )

        return snapshot

    def get_interrupts(
        self,
        snapshot,
    ) -> list:

        return [
            item
            for task in snapshot.tasks
            for item in task.interrupts
        ]

    def submit_decision(
        self,
        thread_id: str,
        decision: ApprovalDecision,
    ):

        snapshot = self.inspect(
            thread_id
        )

        state = snapshot.values

        status = state.get(
            "approval_status"
        )

        if status in self.TERMINAL_STATUSES:

            raise ValueError(
                "Approval workflow is already "
                f"terminal: {status.value}"
            )

        if status != (
            ApprovalStatus.AWAITING_APPROVAL
        ):

            raise ValueError(
                "Workflow is not awaiting "
                "human approval."
            )

        if snapshot.next != (
            "await_approval",
        ):

            raise ValueError(
                "Unexpected pending graph node."
            )

        interrupts = self.get_interrupts(
            snapshot
        )

        if len(interrupts) != 1:

            raise ValueError(
                "Expected exactly one "
                "pending approval interrupt."
            )

        request = state.get(
            "approval_request"
        )

        if request is None:

            raise ValueError(
                "Approval request is missing."
            )

        errors = validate_human_decision(
            request,
            decision,
        )

        if errors:

            raise ValueError(
                "; ".join(errors)
            )

        self.graph.invoke(
            Command(
                resume=decision.model_dump(
                    mode="json"
                )
            ),
            config=self.create_config(
                thread_id
            ),
            durability="sync",
        )

        updated = self.inspect(
            thread_id
        )

        self.publish_memory(
            thread_id,
            updated,
        )

        return updated

    def recover(
        self,
        thread_id: str,
    ):

        snapshot = self.inspect(
            thread_id
        )

        if self.get_interrupts(snapshot):

            raise ValueError(
                "Workflow is waiting for human "
                "input. Submit an approval decision."
            )

        if snapshot.next:

            self.graph.invoke(
                None,
                config=self.create_config(
                    thread_id
                ),
                durability="sync",
            )

        updated = self.inspect(
            thread_id
        )

        self.publish_memory(
            thread_id,
            updated,
        )

        return updated

    def publish_memory(
        self,
        thread_id: str,
        snapshot,
    ):

        state = snapshot.values

        if snapshot.next:

            return

        if state.get("approval_status") not in (
            self.TERMINAL_STATUSES
        ):

            return

        if state.get("status") != "COMPLETED":

            return

        report = state.get("report")

        if report is None:

            return

        # Historical advisory assessment only.
        # This does not record an actual deployment.

        self.memory.save(
            thread_id=thread_id,
            report=report,
        )
