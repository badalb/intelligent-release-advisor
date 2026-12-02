# Phase 10 — LangSmith observability

[Back to README](../README.md)

## Objective

Trace graph execution, tool calls, token usage, latency and cost.

## Concepts covered

RunnableConfig, metadata, tags, streaming events, nested traces.

## Implementation

Configure LangSmith client and tracing context. Tag release, specialist and workflow version. Flatten child runs and aggregate reported usage; stream progress events. Compare normal and fault-injected executions.

## Key files

- `app/observability/tracing.py`
- `app/observability/trace_analyzer.py`
- `app/observability/progress.py`
- `app/evaluation/trace_metrics.py`

## Reproduction / inspection

Inspect LangSmith project intelligent-release-advisor.

## Observed results

REL-030 normal 18.936s / 17 LLM calls / 10 tools; fault 27.039s / 20 calls / 12 tools.

## Lessons and limitations

Trace coverage is not billing reconciliation. read_run() is deprecated; migration remains pending.
