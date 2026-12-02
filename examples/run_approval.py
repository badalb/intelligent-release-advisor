
import argparse
import json
import time

from app.models.approval import (
    ApprovalAction,
    ApprovalDecision,
    ApprovalStatus,
)

from app.persistence.checkpoint_manager import (
    CheckpointManager,
)

from app.services.approval_service import (
    ApprovalService,
)


def print_json(value):

    print(
        json.dumps(
            value,
            indent=2,
            default=str,
        )
    )


def print_snapshot(
    service: ApprovalService,
    snapshot,
):

    state = snapshot.values

    configurable = (
        snapshot.config["configurable"]
    )

    report = state.get("report")

    approval_status = state.get(
        "approval_status"
    )

    request = state.get(
        "approval_request"
    )

    record = state.get(
        "approval_record"
    )

    print(
        "\n========== WORKFLOW STATE =========="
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
        "Release ID:",
        state.get("release_id"),
    )

    print(
        "Investigation status:",
        state.get("status"),
    )

    print(
        "Approval status:",
        approval_status.value
        if approval_status
        else "UNKNOWN",
    )

    print(
        "Next nodes:",
        snapshot.next,
    )

    print(
        "Specialist executions:",
        len(
            state.get(
                "execution_history",
                {},
            )
        ),
    )

    print(
        "Reflection attempts:",
        state.get(
            "reflection_attempts",
            0,
        ),
    )

    if (
        report is not None
        and state.get("status") == "COMPLETED"
    ):

        print(
            "Original recommendation:",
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
            "Original recommendation:",
            "WITHHELD",
        )

    interrupts = service.get_interrupts(
        snapshot
    )

    print(
        "Pending interrupts:",
        len(interrupts),
    )

    if request:

        print(
            "\n========== APPROVAL REQUEST =========="
        )

        print_json(
            request.model_dump(
                mode="json"
            )
        )

    if interrupts:

        print(
            "\n========== INTERRUPT PAYLOAD =========="
        )

        for item in interrupts:

            print_json(
                item.value
            )

    if record:

        print(
            "\n========== APPROVAL RECORD =========="
        )

        print_json(
            record.model_dump(
                mode="json"
            )
        )

    print(
        "\nApproval errors:",
        state.get(
            "approval_errors",
            [],
        ),
    )

    print(
        "Enforcement errors:",
        state.get(
            "enforcement_errors",
            [],
        ),
    )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Human-in-the-loop release "
            "approval workflow"
        )
    )

    parser.add_argument(
        "--action",
        choices=[
            "start",
            "inspect",
            "approve",
            "reject",
            "recover",
        ],
        default="start",
    )

    parser.add_argument(
        "--release-id",
        default="REL-009",
    )

    parser.add_argument(
        "--thread-id",
    )

    parser.add_argument(
        "--approval-id",
    )

    parser.add_argument(
        "--reviewer",
    )

    parser.add_argument(
        "--comments",
    )

    parser.add_argument(
        "--acknowledge",
        nargs="*",
        default=[],
    )

    args = parser.parse_args()

    if (
        args.action != "start"
        and not args.thread_id
    ):

        parser.error(
            "--thread-id is required."
        )

    if args.action in {
        "approve",
        "reject",
    }:

        if not all([
            args.approval_id,
            args.reviewer,
            args.comments,
        ]):

            parser.error(
                "--approval-id, --reviewer "
                "and --comments are required."
            )

    manager = CheckpointManager(
        workflow="approval"
    )

    print(
        "\n========== PERSISTENCE CONFIGURATION =========="
    )

    print_json(
        manager.describe()
    )

    with manager.open() as (
        checkpointer,
        store,
    ):

        service = ApprovalService(
            checkpointer=checkpointer,
            store=store,
        )

        start_time = time.perf_counter()

        try:

            if args.action == "start":

                thread_id, snapshot = (
                    service.start(
                        release_id=args.release_id,
                        thread_id=args.thread_id,
                    )
                )

                print_snapshot(
                    service,
                    snapshot,
                )

            elif args.action == "inspect":

                snapshot = service.inspect(
                    args.thread_id
                )

                print_snapshot(
                    service,
                    snapshot,
                )

            elif args.action in {
                "approve",
                "reject",
            }:

                previous = service.inspect(
                    args.thread_id
                )

                previous_executions = len(
                    previous.values.get(
                        "execution_history",
                        {},
                    )
                )

                action = (
                    ApprovalAction.APPROVE
                    if args.action == "approve"
                    else ApprovalAction.REJECT
                )

                decision = ApprovalDecision(
                    approval_id=args.approval_id,
                    action=action,
                    reviewer=args.reviewer,
                    comments=args.comments,
                    acknowledged_conditions=(
                        args.acknowledge
                    ),
                )

                snapshot = (
                    service.submit_decision(
                        thread_id=args.thread_id,
                        decision=decision,
                    )
                )

                print_snapshot(
                    service,
                    snapshot,
                )

                current_executions = len(
                    snapshot.values.get(
                        "execution_history",
                        {},
                    )
                )

                print(
                    "Additional specialist executions:",
                    current_executions
                    - previous_executions,
                )

            elif args.action == "recover":

                snapshot = service.recover(
                    args.thread_id
                )

                print_snapshot(
                    service,
                    snapshot,
                )

        except ValueError as exc:

            print(
                "\n========== REQUEST REJECTED =========="
            )

            print("Reason:", str(exc))

            raise SystemExit(2)

        finally:

            duration = (
                time.perf_counter()
                - start_time
            )

            print(
                "\nOperation duration:",
                f"{duration:.3f}s",
            )


if __name__ == "__main__":

    main()
