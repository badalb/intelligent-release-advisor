
import argparse
import time

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.config import get_settings

from app.models.agent_finding import SpecialistType

from app.models.release_evidence import RiskLevel

from app.graphs.workflow_graph import (
    create_workflow_graph,
)

from app.graphs.validation_graph import (
    create_validation_graph,
)

from app.state.workflow_state import WorkflowState

from app.nodes.workflow_nodes import (
    investigate,
    record_validation,
    route_validation,
    reassess_specialists,
    route_reassessment,
    complete_workflow,
    escalate_workflow,
)

from examples.run_parallel import (
    evaluate_policy_coverage,
)


def create_demo_graph(fault):

    # Fault injection is deliberately confined
    # to this example, not application code.

    def inject_fault(state):

        if fault == "fatal":

            report = state["report"].model_copy(
                update={
                    "release_id": "INVALID-RELEASE",
                }
            )

            return {
                "report": report,
            }

        executions = dict(
            state["specialist_results"]
        )

        key = SpecialistType.SECURITY.value

        execution = executions[key]

        current_risk = execution.report.risk_level

        incorrect_risk = (
            RiskLevel.LOW
            if current_risk != RiskLevel.LOW
            else RiskLevel.CRITICAL
        )

        modified_report = execution.report.model_copy(
            update={
                "risk_level": incorrect_risk,
            }
        )

        executions[key] = execution.model_copy(
            update={
                "report": modified_report,
            }
        )

        return {
            "specialist_results": executions,
        }

    builder = StateGraph(WorkflowState)

    builder.add_node(
        "investigation",
        investigate,
    )

    builder.add_node(
        "inject_fault",
        inject_fault,
    )

    builder.add_node(
        "validation",
        create_validation_graph(),
    )

    builder.add_node(
        "record_validation",
        record_validation,
    )

    builder.add_node(
        "reassess_specialists",
        reassess_specialists,
    )

    builder.add_node(
        "record_failure",
        record_validation,
    )

    builder.add_node(
        "complete_workflow",
        complete_workflow,
    )

    builder.add_node(
        "escalate_workflow",
        escalate_workflow,
    )

    builder.add_edge(
        START,
        "investigation",
    )

    builder.add_edge(
        "investigation",
        "inject_fault",
    )

    builder.add_edge(
        "inject_fault",
        "validation",
    )

    builder.add_edge(
        "validation",
        "record_validation",
    )

    builder.add_conditional_edges(
        "record_validation",
        route_validation,
        {
            "complete": "complete_workflow",
            "reassess": "reassess_specialists",
            "escalate": "escalate_workflow",
        },
    )

    builder.add_conditional_edges(
        "reassess_specialists",
        route_reassessment,
        {
            "validate": "validation",
            "record_failure": "record_failure",
        },
    )

    builder.add_edge(
        "record_failure",
        "escalate_workflow",
    )

    builder.add_edge(
        "complete_workflow",
        END,
    )

    builder.add_edge(
        "escalate_workflow",
        END,
    )

    return builder.compile()


def main():

    parser = argparse.ArgumentParser(
        description="Run composed release workflow"
    )

    parser.add_argument(
        "--release-id",
        default="REL-030",
    )

    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--fault",
        choices=[
            "none",
            "correctable",
            "fatal",
        ],
        default="none",
    )

    parser.add_argument(
        "--trace-subgraphs",
        action="store_true",
    )

    args = parser.parse_args()

    if args.max_concurrency < 1:

        parser.error(
            "--max-concurrency must be positive"
        )

    settings = get_settings()

    graph = (
        create_workflow_graph()
        if args.fault == "none"
        else create_demo_graph(args.fault)
    )

    print("\n========== PARENT GRAPH ==========\n")

    print(
        graph.get_graph(
            xray=True
        ).draw_mermaid()
    )

    print("\n========== VALIDATION SUBGRAPH ==========\n")

    print(
        create_validation_graph()
        .get_graph()
        .draw_mermaid()
    )

    print("\n========== INVESTIGATION ==========")

    print("Release ID:", args.release_id)

    print("Fault injection:", args.fault)

    print(
        "Maximum reassessment attempts:",
        settings.max_reflection_attempts,
    )

    initial_state = {
        "release_id": args.release_id,
        "reassessment_attempts": 0,
        "validation_history": [],
    }

    config = {
        "recursion_limit": settings.max_graph_steps,
        "max_concurrency": args.max_concurrency,
        "run_name": "release_advisor_workflow",
        "metadata": {
            "release_id": args.release_id,
            "workflow_version": "composed",
            "fault_injection": args.fault,
        },
        "tags": [
            "release-advisor",
            "subgraphs",
            "conditional-routing",
        ],
    }

    start_time = time.perf_counter()

    result = None

    if args.trace_subgraphs:

        print("\n========== SUBGRAPH EVENTS ==========")

        for namespace, snapshot in graph.stream(
            initial_state,
            config=config,
            stream_mode="values",
            subgraphs=True,
        ):

            if namespace:

                print(
                    "Subgraph:",
                    " / ".join(namespace),
                    "| State keys:",
                    sorted(snapshot.keys()),
                )

            else:

                result = snapshot

    else:

        result = graph.invoke(
            initial_state,
            config=config,
        )

    duration = (
        time.perf_counter() - start_time
    )

    if result is None:

        raise RuntimeError(
            "Workflow returned no final state"
        )

    print(
        "\n========== VALIDATION HISTORY =========="
    )

    for index, validation in enumerate(
        result.get("validation_history", []),
        start=1,
    ):

        print(f"\nValidation pass: {index}")

        print(
            validation.model_dump_json(
                indent=2
            )
        )

    status = result["status"]

    report = result.get("report")

    if status == "COMPLETED" and report is not None:

        print(
            "\n========== RELEASE REPORT =========="
        )

        print(
            report.model_dump_json(
                indent=2
            )
        )

        print(
            "\n========== POLICY EVALUATION =========="
        )

        evaluate_policy_coverage(
            args.release_id,
            report,
        )

    else:

        print(
            "\nReport withheld: "
            "workflow requires escalation."
        )

    history = result.get(
        "execution_history",
        {},
    )

    print(
        "\n========== EXECUTION SUMMARY =========="
    )

    print("Status:", status)

    print(
        "Recommendation:",
        report.recommendation.value
        if status == "COMPLETED" and report
        else "WITHHELD",
    )

    print(
        "Validation outcome:",
        result["validation_result"].outcome.value,
    )

    print(
        "Validation passes:",
        len(result["validation_history"]),
    )

    print(
        "Reassessment attempts:",
        result["reassessment_attempts"],
    )

    print(
        "Unique specialists:",
        len(result.get("specialist_results", {})),
    )

    print(
        "Total specialist executions:",
        len(history),
    )

    print(
        "Total tool calls:",
        sum(
            execution.tool_calls
            for execution in history.values()
        ),
    )

    print(
        "Validation errors:",
        result.get("validation_errors", []),
    )

    print(
        "End-to-end duration:",
        f"{duration:.2f}s",
    )


if __name__ == "__main__":

    main()
