# Phase 06 — Validation and reassessment

[Back to README](../README.md)

## Objective

Validate candidate reports and repair correctable inconsistencies.

## Concepts covered

Validation subgraphs, conditional edges, bounded loops.

## Implementation

Classify validation as VALID, CORRECTABLE or FATAL. Check identity, coverage, evidence, policy assignment and risk consistency. Reassess affected specialists only; escalate fatal or exhausted cases.

## Key files

- `app/services/report_validator.py`
- `app/models/validation_result.py`
- `app/state/validation_state.py`
- `app/graphs/validation_graph.py`
- `app/nodes/workflow_nodes.py`

## Reproduction / inspection

Inspect validation history.

## Observed results

REL-030: two risk inconsistencies corrected; 7 specialist executions, 14 tools, 46.99s; final VALID.

## Lessons and limitations

A schema-valid response can still violate domain rules.
