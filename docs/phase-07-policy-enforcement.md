# Phase 07 — Policy enforcement

[Back to README](../README.md)

## Objective

Make policy correctness deterministic and fail closed.

## Concepts covered

Policy engine, reconciliation, targeted reflection, conditional termination.

## Implementation

Evaluate all 22 policies independently of the model. Normalize risk, compare expected and actual findings, reflect on affected specialists, then validate the aggregated report. Escalate if reconciliation fails within budget.

## Key files

- `app/policies/policy_engine.py`
- `app/models/policy_evaluation.py`
- `app/services/policy_reconciler.py`
- `app/nodes/enforced_nodes.py`
- `app/graphs/enforced_graph.py`

## Reproduction / inspection

Inspect reconciliation history and enforcement errors.

## Observed results

30/30 policy engine development cases; REL-030 normal 20.37s, injected missing INFRA-001 recovered after one reflection (72.19s).

## Lessons and limitations

Reflection repairs omissions but is not guaranteed to converge; exhausted cases must withhold advice.
