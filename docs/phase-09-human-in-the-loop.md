# Phase 09 — Human in the loop

[Back to README](../README.md)

## Objective

Require explicit human review for eligible V3 assessments.

## Concepts covered

interrupt, Command(resume=...), durable state, approval eligibility.

## Implementation

Check policy compliance and validated decision before interrupting. Persist approval request; validate reviewer response and acknowledged conditions before resuming. Block NO_GO; reject duplicate terminal submissions. Publish advisory memory only for eligible completed records.

## Key files

- `app/models/approval.py`
- `app/state/approval_state.py`
- `app/nodes/approval_nodes.py`
- `app/graphs/approval_graph.py`
- `app/services/approval_service.py`

## Reproduction / inspection

Inspect approval thread and pending interrupt.

## Observed results

REL-009 resumed to CONDITIONALLY_APPROVED after SEC-004 acknowledgment; REL-030 BLOCKED without interrupt; duplicate submission rejected.

## Lessons and limitations

Acknowledgment is not proof of remediation. V4 UI does not integrate this V3 approval graph.
