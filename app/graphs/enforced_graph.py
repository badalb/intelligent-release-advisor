
from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from app.state.enforced_state import EnforcedState

from app.graphs.validation_graph import (
    create_validation_graph,
)

from app.nodes.enforced_nodes import (
    investigate_safely,
    route_investigation,
    evaluate_policies,
    route_policy_evaluation,
    normalize_risks,
    reconcile_policies,
    route_reconciliation,
    reflect_specialists,
    route_reflection,
    aggregate_enforced_report,
    route_aggregation,
    route_final_validation,
    complete_enforced_workflow,
    escalate_enforced_workflow,
)


def create_enforced_graph(
    fault: str = "none",
):

    if fault not in {
        "none",
        "missing-policy",
    }:

        raise ValueError(
            f"Unsupported demo fault: {fault}"
        )

    builder = StateGraph(EnforcedState)

    builder.add_node(
        "investigation",
        investigate_safely,
    )

    builder.add_node(
        "evaluate_policies",
        evaluate_policies,
    )

    builder.add_node(
        "normalize_risks",
        normalize_risks,
    )

    builder.add_node(
        "reconcile_policies",
        reconcile_policies,
    )

    builder.add_node(
        "reflect_specialists",
        reflect_specialists,
    )

    builder.add_node(
        "aggregate_report",
        aggregate_enforced_report,
    )

    builder.add_node(
        "validation",
        create_validation_graph(),
    )

    builder.add_node(
        "complete_workflow",
        complete_enforced_workflow,
    )

    builder.add_node(
        "escalate_workflow",
        escalate_enforced_workflow,
    )

    builder.add_edge(
        START,
        "investigation",
    )

    builder.add_conditional_edges(
        "investigation",
        route_investigation,
        {
            "evaluate": "evaluate_policies",
            "escalate": "escalate_workflow",
        },
    )

    next_node = "normalize_risks"

    if fault == "missing-policy":

        # Controlled demonstration only.
        # Remove one applicable policy from
        # the current specialist assessment.

        def inject_missing_policy(state):

            matches = (
                state["policy_evaluation"].blockers
                + state["policy_evaluation"].conditions
            )

            executions = dict(
                state["specialist_results"]
            )

            for match in matches:

                key = match.specialist.value

                execution = executions[key]

                report = execution.report

                blockers = [
                    finding
                    for finding in report.blockers
                    if finding.policy_id != match.policy_id
                ]

                conditions = [
                    finding
                    for finding in report.conditions
                    if finding.policy_id != match.policy_id
                ]

                removed = (
                    len(blockers) != len(report.blockers)
                    or
                    len(conditions) != len(report.conditions)
                )

                if not removed:

                    continue

                modified = report.model_copy(
                    update={
                        "blockers": blockers,
                        "conditions": conditions,
                    }
                )

                executions[key] = execution.model_copy(
                    update={
                        "report": modified,
                    }
                )

                return {
                    "specialist_results": executions,
                }

            return {}

        builder.add_node(
            "inject_missing_policy",
            inject_missing_policy,
        )

        builder.add_edge(
            "inject_missing_policy",
            "normalize_risks",
        )

        next_node = "inject_missing_policy"

    builder.add_conditional_edges(
        "evaluate_policies",
        route_policy_evaluation,
        {
            "normalize": next_node,
            "escalate": "escalate_workflow",
        },
    )

    builder.add_edge(
        "normalize_risks",
        "reconcile_policies",
    )

    builder.add_conditional_edges(
        "reconcile_policies",
        route_reconciliation,
        {
            "aggregate": "aggregate_report",
            "reflect": "reflect_specialists",
            "escalate": "escalate_workflow",
        },
    )

    builder.add_conditional_edges(
        "reflect_specialists",
        route_reflection,
        {
            "normalize": "normalize_risks",
            "escalate": "escalate_workflow",
        },
    )

    builder.add_conditional_edges(
        "aggregate_report",
        route_aggregation,
        {
            "validate": "validation",
            "escalate": "escalate_workflow",
        },
    )

    builder.add_conditional_edges(
        "validation",
        route_final_validation,
        {
            "complete": "complete_workflow",
            "escalate": "escalate_workflow",
        },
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
