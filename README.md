# Intelligent Software Release Advisor

A policy-driven agentic AI application for assessing software release readiness using LangGraph, LangSmith and OpenAI. It combines deterministic policy evaluation with focused LLM-generated explanations, remediation and executive summaries.

## Capabilities

- Five specialist domains: code, quality, security, infrastructure and rollback.
- 22 deterministic policies; GO, CONDITIONAL_GO or NO_GO recommendations.
- Parallel specialist execution, structured outputs, evidence references and targeted corrective reflection.
- Fail-closed report validation, LangSmith tracing and comparative evaluation.
- V3 checkpointing, replay, diagnostic forks and human approval demonstrations.
- V4 FastAPI and Streamlit local advisory interface.

## Architecture

```mermaid
flowchart TD
    A[Streamlit] --> B[FastAPI]
    B --> C[Load release evidence]
    C --> D[Deterministic dispatch]
    D --> E[Five parallel specialist workers]
    E --> F[Policy reconciliation]
    F -->|Mismatch within budget| G[Targeted reflection]
    G --> F
    F -->|Compliant| H[Risk normalization and synthesis]
    F -->|Budget exhausted| X[Withhold assessment]
    H --> I[Final validation]
    I -->|Valid| J[Advisory report]
    I -->|Invalid| X
```

V3 uses an LLM supervisor and tool-driven specialist subgraphs. V4 removes unnecessary tool discovery and supervisor planning, injects evidence and expected policy findings directly, and uses one final synthesis call. Policy decisions are deterministic; narrative quality is still model-dependent.

## Technology stack

Python 3.12, LangGraph, LangChain, OpenAI (gpt-4.1-mini), LangSmith, Pydantic, SQLite, FastAPI, Streamlit.

## Local setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a local `.env` with your own credentials (never commit it):

```dotenv
OPENAI_API_KEY=your-key
OPENAI_CHAT_MODEL=gpt-4.1-mini
OPENAI_JUDGE_MODEL=gpt-4.1-mini
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-key
LANGSMITH_ENDPOINT=https://apac.api.smith.langchain.com
LANGSMITH_PROJECT=intelligent-release-advisor
LANGSMITH_DATASET_NAME=intelligent-release-advisor
MAX_GRAPH_STEPS=50
MAX_REFLECTION_ATTEMPTS=2
MAX_SUPERVISOR_ROUNDS=3
EVALUATION_MAX_CONCURRENCY=2
```

Use the endpoint and workspace appropriate to your LangSmith account. Existing release fixtures reside in `data/releases/`; development and holdout datasets reside in `data/evaluation/`.

## Run the application

```bash
# Terminal 1 (activated virtual environment)
uvicorn app.main:app --port 8000
# Terminal 2 (activated virtual environment)
streamlit run streamlit_app.py
```

Open http://localhost:8501 for the dashboard and http://localhost:8000/docs for Swagger. Try REL-001 (GO), REL-009 (CONDITIONAL_GO), REL-030 (NO_GO).

| Endpoint | Purpose |
|---|---|
| GET /health | Health check |
| GET /api/releases | List releases |
| POST /api/releases/{release_id}/assess | Run V4 assessment |

## Evaluation commands

```bash
python -m examples.run_evaluation --dataset-file data/evaluation/release_evaluation_dataset.json
python -m examples.run_v4_evaluation --dataset-file data/evaluation/release_evaluation_dataset.json
python -m examples.run_holdout_evaluation --version v3
python -m examples.run_holdout_evaluation --version v4
```

These commands perform new paid inference and create experiments. For historical analysis, use `examples.analyze_evaluation_traces` with `--baseline-report` pointing to an original workflow report, not cached rejudged outputs.

## Benchmark results

Development (30 cases; same frozen policy-aware judge for narrative comparison):

| Metric | V3 | V4 |
|---|---:|---:|
| Decision accuracy | 100% | 100% |
| Blocker / condition micro F1 | 1.0 / 1.0 | 1.0 / 1.0 |
| LLM calls | 547 | 181 |
| Tool calls | 322 | 0 |
| Tokens | 654,039 | 151,168 |
| Traced workflow cost | $0.377460 | $0.0894448 |
| Mean latency | 19.781s | 6.136s |
| P95 latency | 40.459s | 8.755s |
| Explanation quality | 0.9083 | 0.8917 |

Holdout (12 synthetic held-back cases, four per decision):

| Metric | V3 | V4 |
|---|---:|---:|
| Completion / decision accuracy | 11/12 | 12/12 |
| Blocker micro F1 | 0.8276 | 1.0 |
| Condition micro F1 | 0.75 | 1.0 |
| Mean latency | 33.327s | 6.478s |
| P95 latency | 77.256s | 11.892s |
| Groundedness | 0.9167 | 0.9792 |
| Explanation quality | 0.75 | 0.8125 |
| Unsafe recommendations (expected NO_GO) | 0/4 | 0/4 |

V4 reduced development tokens by 76.9%, traced cost by 76.3%, and mean latency by 69.0%. Holdout mean latency fell 80.6%. V3 withheld one holdout assessment; its exact cause is unverified. Missing findings from that withheld report count as false negatives. V4 had one judge-flagged unsupported claim on holdout. Explanation target 0.95 was not met. Costs exclude judge inference and are not invoice totals. These results do not establish production reliability.

## Phase-by-phase documentation

1. [Project setup](docs/phase-01-project-setup.md)
2. [Evidence and baseline](docs/phase-02-evidence-and-baseline.md)
3. [Specialist agents](docs/phase-03-specialist-agents.md)
4. [Parallel execution](docs/phase-04-parallel-execution.md)
5. [Supervisor orchestration](docs/phase-05-supervisor-orchestration.md)
6. [Validation and reassessment](docs/phase-06-validation-and-reassessment.md)
7. [Policy enforcement](docs/phase-07-policy-enforcement.md)
8. [Persistence and checkpointing](docs/phase-08-persistence-and-checkpointing.md)
9. [Human in the loop](docs/phase-09-human-in-the-loop.md)
10. [LangSmith observability](docs/phase-10-langsmith-observability.md)
11. [Baseline evaluation](docs/phase-11-baseline-evaluation.md)
12. [Workflow optimization](docs/phase-12-workflow-optimization.md)
13. [API and Streamlit](docs/phase-13-api-and-streamlit.md)
14. [Project documentation](docs/phase-14-project-documentation.md)

## Scope and limitations

This is a learning and portfolio project using synthetic evidence, not an automated production release gate. V4 UI is advisory only; V3 persistence and human approval are not integrated into V4. No authentication or asynchronous job processing is implemented in the demo. The judge is not independently human-calibrated. LangSmith SDK deprecation migration remains pending. Documentation is based on recorded implementation and evaluation results, not a fresh source-code audit.
