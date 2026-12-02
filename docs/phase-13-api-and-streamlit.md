# Phase 13 — API and Streamlit

[Back to README](../README.md)

## Objective

Expose V4 as a local interactive demonstration.

## Concepts covered

FastAPI endpoints, synchronous graph invocation, Streamlit session state.

## Implementation

List release fixtures, validate requested ID, invoke V4 with tracing, return report only when completed and validated. Display decision, risk, findings, evidence, actions and metrics; offer JSON download.

## Key files

- `app/main.py`
- `streamlit_app.py`

## Reproduction / inspection

```bash
uvicorn app.main:app --port 8000
# Separate activated terminal:
streamlit run streamlit_app.py
```

## Observed results

User confirmed output visible in UI. Full three-decision regression and download verification not recorded.

## Lessons and limitations

No authentication, background jobs or V4 approval integration; advisory only.
