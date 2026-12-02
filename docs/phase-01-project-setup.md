# Phase 01 — Project setup

[Back to README](../README.md)

## Objective

Establish a reproducible Python 3.12 environment and project configuration.

## Concepts covered

Virtual environments, Pydantic settings, separation of configuration and application code.

## Implementation

Configure OpenAI and LangSmith credentials, APAC endpoint, model names, recursion and reflection budgets, release paths and SQLite persistence. Keep secrets outside source control.

## Key files

- `app/config.py`
- `.env`
- `requirements.txt`

## Reproduction / inspection

```bash
python --version
```

## Observed results

Local environment supported subsequent graph execution. No independent dependency lock audit.

## Lessons and limitations

A graph recursion limit is a safety bound, not a business retry policy.
