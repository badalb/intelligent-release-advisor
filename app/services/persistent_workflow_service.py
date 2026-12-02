
from uuid import uuid4

from app.config import get_settings

from app.graphs.enforced_graph import (
    create_enforced_graph,
)

from app.persistence.release_memory import (
    ReleaseMemory,
)


class PersistentWorkflowService:
    """
    Provides persistent execution and checkpoint
    management for the policy-enforced workflow.
    """

    def __init__(
        self,
        checkpointer,
        store,
    ):

        self.settings = get_settings()

        self.memory = ReleaseMemory(store)

        existing_graph = create_enforced_graph()

        self.graph = existing_graph.builder.compile(
            checkpointer=checkpointer,
            store=store,
        )

    def create_thread_id(
        self,
        release_id: str,
    ) -> str:

        return (
            f"{release_id.lower()}-"
            f"{uuid4().hex[:12]}"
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
                "release_advisor_persistent"
            ),
            "metadata": {
                "investigation_thread_id": (
                    thread_id
                ),
                "workflow_version": (
                    "v3-persistent"
                ),
            },
            "tags": [
                "release-advisor",
                "persistence",
                "v3",
            ],
        }

    def initial_state(
        self,
        release_id: str,
    ) -> dict:

        return {
            "release_id": release_id,
            "reassessment_attempts": 0,
            "reflection_attempts": 0,
            "validation_history": [],
            "reconciliation_history": [],
            "normalization_history": [],
            "enforcement_errors": [],
        }

    def persist_completed_assessment(
        self,
        thread_id: str,
        result: dict,
    ) -> None:

        if result.get("status") != "COMPLETED":

            return

        report = result.get("report")

        if report is None:

            return

        self.memory.save(
            thread_id=thread_id,
            report=report,
        )

    def run(
        self,
        release_id: str,
        thread_id: str | None = None,
    ) -> tuple[str, dict]:

        thread_id = (
            thread_id
            or self.create_thread_id(release_id)
        )

        config = self.create_config(
            thread_id
        )

        existing = self.graph.get_state(
            config
        )

        if existing.values:

            raise ValueError(
                f"Thread already exists: {thread_id}. "
                "Use resume, replay or a new thread."
            )

        result = self.graph.invoke(
            self.initial_state(release_id),
            config=config,
        )

        self.persist_completed_assessment(
            thread_id,
            result,
        )

        return thread_id, result

    def inspect(
        self,
        thread_id: str,
    ):

        snapshot = self.graph.get_state(
            self.create_config(thread_id)
        )

        if not snapshot.values:

            raise ValueError(
                f"Unknown thread: {thread_id}"
            )

        return snapshot

    def history(
        self,
        thread_id: str,
    ) -> list:

        self.inspect(thread_id)

        return list(
            self.graph.get_state_history(
                self.create_config(thread_id)
            )
        )

    def find_checkpoint(
        self,
        thread_id: str,
        checkpoint_id: str,
    ):

        for snapshot in self.history(thread_id):

            current_id = (
                snapshot.config["configurable"]
                .get("checkpoint_id")
            )

            if current_id == checkpoint_id:

                return snapshot

        raise ValueError(
            f"Checkpoint {checkpoint_id} "
            f"not found in thread {thread_id}"
        )

    def historical_config(
        self,
        thread_id: str,
        snapshot,
    ) -> dict:

        config = self.create_config(
            thread_id
        )

        config["configurable"].update(
            snapshot.config["configurable"]
        )

        return config

    def resume(
        self,
        thread_id: str,
    ) -> dict:

        snapshot = self.inspect(
            thread_id
        )

        if not snapshot.next:

            result = dict(snapshot.values)

        else:

            result = self.graph.invoke(
                None,
                config=self.create_config(
                    thread_id
                ),
            )

        self.persist_completed_assessment(
            thread_id,
            result,
        )

        return result

    def replay(
        self,
        thread_id: str,
        checkpoint_id: str,
    ) -> dict:

        snapshot = self.find_checkpoint(
            thread_id,
            checkpoint_id,
        )

        if not snapshot.next:

            raise ValueError(
                "Choose an earlier checkpoint "
                "with pending graph nodes."
            )

        config = self.historical_config(
            thread_id,
            snapshot,
        )

        result = self.graph.invoke(
            None,
            config=config,
        )

        # Experimental replay results are not
        # automatically written to shared memory.

        return result

    def fork(
        self,
        thread_id: str,
        checkpoint_id: str,
        updates: dict,
        as_node: str,
    ) -> tuple[dict, dict]:

        snapshot = self.find_checkpoint(
            thread_id,
            checkpoint_id,
        )

        # Restrict this demonstration to
        # non-authoritative diagnostic state.

        allowed_fields = {
            "normalization_history",
        }

        unexpected = (
            set(updates) - allowed_fields
        )

        if unexpected:

            raise ValueError(
                "Unsafe state modification: "
                f"{sorted(unexpected)}"
            )

        if as_node != "normalize_risks":

            raise ValueError(
                "This demonstration only permits "
                "forking after normalize_risks."
            )

        if snapshot.next != (
            "reconcile_policies",
        ):

            raise ValueError(
                "Select a checkpoint immediately "
                "before reconcile_policies."
            )

        config = self.historical_config(
            thread_id,
            snapshot,
        )

        fork_config = self.graph.update_state(
            config,
            values=updates,
            as_node=as_node,
        )

        execution_config = self.create_config(
            thread_id
        )

        execution_config["configurable"].update(
            fork_config["configurable"]
        )

        result = self.graph.invoke(
            None,
            config=execution_config,
        )

        # Do not publish experimental fork
        # results to shared release memory.

        return fork_config, result

    def get_memory(
        self,
        service_name: str,
        limit: int = 20,
    ) -> list[dict]:

        return self.memory.search(
            service_name=service_name,
            limit=limit,
        )
