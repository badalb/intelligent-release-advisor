# Phase 02 — Evidence and baseline

[Back to README](../README.md)

## Objective

Model release evidence and establish a simple assessment baseline.

## Concepts covered

Typed state, structured evidence, deterministic validation, synthetic fixtures.

## Implementation

Define five evidence groups: code, quality, security, infrastructure and rollback. Require unique evidence IDs. Generate 30 development scenarios spanning GO, CONDITIONAL_GO and NO_GO. Load release JSON by ID and validate report identity and evidence references.

## Key files

- `app/models/release_evidence.py`
- `app/models/release_report.py`
- `app/nodes/baseline_nodes.py`
- `scripts/generate_dataset.py`

## Reproduction / inspection

```bash
python scripts/generate_dataset.py
```

## Observed results

Development distribution: 8 GO, 10 conditional, 12 NO_GO. Baseline-specific timing not retained.

## Lessons and limitations

Typed evidence distinguishes unknown (null) from false; do not invent missing facts.
