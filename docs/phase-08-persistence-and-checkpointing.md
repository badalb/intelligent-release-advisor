# Phase 08 — Persistence and checkpointing

[Back to README](../README.md)

## Objective

Persist workflow state and support inspection, replay and diagnostic forks.

## Concepts covered

SQLite checkpointer, thread IDs, checkpoints, Store, serialization.

## Implementation

Compile V3 graph with checkpointer and Store. Use unique thread IDs, inspect history, replay from a checkpoint, fork diagnostic state without modifying original history. Store advisory summaries by service. Restrict custom serialization types; disable pickle fallback.

## Key files

- `app/persistence/checkpoint_manager.py`
- `app/persistence/release_memory.py`
- `app/services/persistent_workflow_service.py`

## Reproduction / inspection

Inspect thread checkpoint history.

## Observed results

REL-030: 9 initial checkpoints; replay before reconciliation ~16ms; diagnostic fork ~15ms; original retained; 19 total checkpoints; one advisory memory record.

## Lessons and limitations

Checkpoint state is execution history; Store is cross-thread application memory. Replay can repeat downstream effects.
