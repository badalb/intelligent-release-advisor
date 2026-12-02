
import argparse
import json
import time

from app.persistence.checkpoint_manager import (
    CheckpointManager,
)

from app.services.persistent_workflow_service import (
    PersistentWorkflowService,
)


def print_result(result: dict):

    status = result.get(
        "status",
        "UNKNOWN",
    )

    report = result.get("report")

    print("\n========== RESULT ==========")

    print("Status:", status)

    print(
        "Release ID:",
        result.get("release_id"),
    )

    if status == "COMPLETED" and report:

        print(
            "Recommendation:",
            report.recommendation.value,
        )

        print(
            "Risk level:",
            report.risk_level.value,
        )

        print(
            "Mandatory blockers:",
            len(report.blockers),
        )

        print(
            "Conditional risks:",
            len(report.conditions),
        )

    else:

        print(
            "Recommendation:",
            "WITHHELD",
        )

    validation = result.get(
        "validation_result"
    )

    print(
        "Validation:",
        validation.outcome.value
        if validation
        else "NOT_EXECUTED",
    )

    print(
        "Reflection attempts:",
        result.get("reflection_attempts", 0),
    )

    print(
        "Specialist executions:",
        len(
            result.get("execution_history", {})
        ),
    )

    print(
        "Enforcement errors:",
        result.get("enforcement_errors", []),
    )


def print_snapshot(snapshot):

    print("\n========== STATE SNAPSHOT ==========")

    configurable = snapshot.config.get(
        "configurable",
        {},
    )

    print(
        "Thread ID:",
        configurable.get("thread_id"),
    )

    print(
        "Checkpoint ID:",
        configurable.get("checkpoint_id"),
    )

    print(
        "Created at:",
        snapshot.created_at,
    )

    print(
        "Next nodes:",
        snapshot.next,
    )

    print(
        "State keys:",
        sorted(snapshot.values.keys()),
    )

    print(
        "Metadata:",
        json.dumps(
            snapshot.metadata or {},
            indent=2,
            default=str,
        ),
    )

    print_result(
        dict(snapshot.values)
    )


def print_history(history):

    print("\n========== CHECKPOINT HISTORY ==========")

    print(
        "Total checkpoints:",
        len(history),
    )

    for index, snapshot in enumerate(
        reversed(history),
        start=1,
    ):

        metadata = snapshot.metadata or {}

        checkpoint_id = (
            snapshot.config["configurable"]
            .get("checkpoint_id")
        )

        print(
            f"\nCheckpoint {index}"
        )

        print("  ID:", checkpoint_id)

        print(
            "  Step:",
            metadata.get("step"),
        )

        print(
            "  Source:",
            metadata.get("source"),
        )

        print(
            "  Status:",
            snapshot.values.get("status"),
        )

        print(
            "  Next:",
            snapshot.next,
        )


def print_memory(records):

    print("\n========== LONG-TERM MEMORY ==========")

    print(
        "Stored assessments:",
        len(records),
    )

    print(
        json.dumps(
            records,
            indent=2,
        )
    )


def find_demo_checkpoint(history):

    for snapshot in history:

        if snapshot.next == (
            "reconcile_policies",
        ):

            return snapshot

    raise RuntimeError(
        "No checkpoint found before "
        "reconcile_policies."
    )


def run_demo(
    service: PersistentWorkflowService,
    release_id: str,
):

    print("\n========== START INVESTIGATION ==========")

    start = time.perf_counter()

    thread_id, result = service.run(
        release_id
    )

    duration = time.perf_counter() - start

    print("Thread ID:", thread_id)

    print_result(result)

    print(
        "Investigation duration:",
        f"{duration:.2f}s",
    )

    if result.get("status") != "COMPLETED":

        print(
            "Demo stopped because investigation "
            "did not complete."
        )

        return

    snapshot = service.inspect(
        thread_id
    )

    print_snapshot(snapshot)

    history = service.history(
        thread_id
    )

    print_history(history)

    release = result["release"]

    records = service.get_memory(
        release.service_name
    )

    print_memory(records)

    selected = find_demo_checkpoint(
        history
    )

    checkpoint_id = (
        selected.config["configurable"]
        ["checkpoint_id"]
    )

    print(
        "\n========== SELECTED TIME TRAVEL CHECKPOINT =========="
    )

    print("Checkpoint ID:", checkpoint_id)

    print("Next nodes:", selected.next)

    print("\n========== REPLAY ==========")

    replay_start = time.perf_counter()

    replay_result = service.replay(
        thread_id=thread_id,
        checkpoint_id=checkpoint_id,
    )

    replay_duration = (
        time.perf_counter() - replay_start
    )

    print_result(replay_result)

    print(
        "Replay duration:",
        f"{replay_duration:.3f}s",
    )

    print(
        "Additional specialist executions:",
        len(
            replay_result.get(
                "execution_history",
                {},
            )
        )
        -
        len(
            selected.values.get(
                "execution_history",
                {},
            )
        ),
    )

    print("\n========== FORK ==========")

    normalization_history = list(
        selected.values.get(
            "normalization_history",
            [],
        )
    )

    normalization_history.append(
        "TIME_TRAVEL_DEMO: "
        "diagnostic state modified in fork."
    )

    fork_start = time.perf_counter()

    fork_config, fork_result = service.fork(
        thread_id=thread_id,
        checkpoint_id=checkpoint_id,
        updates={
            "normalization_history": (
                normalization_history
            ),
        },
        as_node="normalize_risks",
    )

    fork_duration = (
        time.perf_counter() - fork_start
    )

    print(
        "Fork checkpoint:",
        fork_config["configurable"].get(
            "checkpoint_id"
        ),
    )

    print_result(fork_result)

    print(
        "Fork duration:",
        f"{fork_duration:.3f}s",
    )

    print(
        "Fork normalization history:",
        fork_result.get(
            "normalization_history",
            [],
        ),
    )

    original = service.find_checkpoint(
        thread_id,
        checkpoint_id,
    )

    original_history = original.values.get(
        "normalization_history",
        [],
    )

    print(
        "Original checkpoint history:",
        original_history,
    )

    updated_history = service.history(
        thread_id
    )

    print(
        "\n========== PERSISTENCE SUMMARY =========="
    )

    print("Thread ID:", thread_id)

    print(
        "Original checkpoint count:",
        len(history),
    )

    print(
        "Checkpoint count after replay and fork:",
        len(updated_history),
    )

    print(
        "Original checkpoint preserved:",
        original_history
        ==
        selected.values.get(
            "normalization_history",
            [],
        ),
    )

    print(
        "Fork modification present:",
        any(
            entry.startswith("TIME_TRAVEL_DEMO:")
            for entry in fork_result.get(
                "normalization_history",
                [],
            )
        ),
    )

    print(
        "Historical memory available:",
        bool(records),
    )

    print(
        "Investigation duration:",
        f"{duration:.2f}s",
    )

    print(
        "Replay duration:",
        f"{replay_duration:.3f}s",
    )

    print(
        "Fork duration:",
        f"{fork_duration:.3f}s",
    )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Persistent release advisor "
            "and time travel demonstration"
        )
    )

    parser.add_argument(
        "--action",
        choices=[
            "demo",
            "run",
            "inspect",
            "history",
            "resume",
            "replay",
            "memory",
        ],
        default="demo",
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--thread-id",
    )

    parser.add_argument(
        "--checkpoint-id",
    )

    parser.add_argument(
        "--service-name",
        default="authorization-service",
    )

    args = parser.parse_args()

    if args.action in {
        "inspect",
        "history",
        "resume",
        "replay",
    } and not args.thread_id:

        parser.error(
            "--thread-id is required "
            "for this action"
        )

    if (
        args.action == "replay"
        and not args.checkpoint_id
    ):

        parser.error(
            "--checkpoint-id is required "
            "for replay"
        )

    manager = CheckpointManager()

    print("\n========== PERSISTENCE CONFIGURATION ==========")

    print(
        json.dumps(
            manager.describe(),
            indent=2,
        )
    )

    with manager.open() as (
        checkpointer,
        store,
    ):

        service = PersistentWorkflowService(
            checkpointer=checkpointer,
            store=store,
        )

        if args.action == "demo":

            run_demo(
                service,
                args.release_id,
            )

        elif args.action == "run":

            thread_id, result = service.run(
                release_id=args.release_id,
                thread_id=args.thread_id,
            )

            print("Thread ID:", thread_id)

            print_result(result)

        elif args.action == "inspect":

            print_snapshot(
                service.inspect(
                    args.thread_id
                )
            )

        elif args.action == "history":

            print_history(
                service.history(
                    args.thread_id
                )
            )

        elif args.action == "resume":

            print_result(
                service.resume(
                    args.thread_id
                )
            )

        elif args.action == "replay":

            print_result(
                service.replay(
                    thread_id=args.thread_id,
                    checkpoint_id=(
                        args.checkpoint_id
                    ),
                )
            )

        elif args.action == "memory":

            print_memory(
                service.get_memory(
                    args.service_name
                )
            )


if __name__ == "__main__":

    main()
