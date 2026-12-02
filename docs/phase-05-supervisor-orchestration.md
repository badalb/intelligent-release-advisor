# Phase 05 — Supervisor orchestration

[Back to README](../README.md)

## Objective

Coordinate dynamic specialist delegation and bounded investigation.

## Concepts covered

Command, Send, conditional routing, nested graphs.

## Implementation

Supervisor proposes DELEGATE or COMPLETE. Deterministic coverage checks add missing specialists, deduplicate tasks and enforce round limits. Workers run specialist graphs and return reports plus history. Aggregate only after required coverage.

## Key files

- `app/agents/supervisor_agent.py`
- `app/models/investigation_plan.py`
- `app/nodes/supervisor_nodes.py`
- `app/graphs/supervisor_graph.py`

## Reproduction / inspection

Inspect supervisor plan and execution history.

## Observed results

REL-030: supervisor initially selected four specialists; coverage added CODE. Five parallel workers, 22.42s end-to-end.

## Lessons and limitations

Autonomy introduces extra calls; mandatory coverage should not depend on model judgment.
