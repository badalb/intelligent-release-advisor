# Phase 03 — Specialist agents

[Back to README](../README.md)

## Objective

Build five focused agents with structured outputs.

## Concepts covered

Tool calling, structured output, messages reducer, conditional routing.

## Implementation

Bind evidence and policy tools to each specialist. Route model tool requests to ToolNode and back to the model; generate a typed SpecialistReport after tool use. Restrict findings to assigned policies and evidence.

## Key files

- `app/agents/specialist_agent.py`
- `app/graphs/specialist_graph.py`
- `app/state/specialist_state.py`
- `app/tools/release_tools.py`
- `app/prompts/specialist_prompts.py`
- `app/models/agent_finding.py`
- `app/policies/policy_catalog.py`

## Reproduction / inspection

Inspect specialist graph and SpecialistReport.

## Observed results

Five specialist domains implemented; later parallel run verified two tools per specialist.

## Lessons and limitations

Structured output constrains shape, not factual correctness.
