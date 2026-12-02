# Phase 12 — Workflow optimization

[Back to README](../README.md)

## Objective

Reduce unnecessary autonomy while preserving policy correctness.

## Concepts covered

Deterministic dispatch, direct context injection, parallel workers, bounded reflection, single synthesis call.

## Implementation

Inject evidence and expected policy matches into structured specialist prompts. Dispatch all five workers directly; reconcile outputs and reflect only on discrepancies. Normalize risk, synthesize executive summary once, validate final report and withhold on failure. Freeze V4 before evaluating 12 held-back cases.

## Key files

- `app/agents/optimized_specialist_agent.py`
- `app/graphs/optimized_graph.py`
- `app/graphs/optimized_enforced_graph.py`
- `app/graphs/v4_graph.py`
- `app/agents/synthesis_agent.py`
- `app/nodes/optimized_final_nodes.py`
- `examples/run_v4_evaluation.py`
- `examples/run_holdout_evaluation.py`

## Reproduction / inspection

```bash
python -m examples.run_holdout_evaluation --version v4
```

## Observed results

Development: 30/30 correct, 181 LLM calls, 151168 tokens, $0.0894448, mean 6.136s. Holdout: 12/12 correct, 60 specialist executions, no reflection, mean 6.478s.

## Lessons and limitations

One holdout unsupported claim flagged by judge; explanation below target. Local development validation-key correction did not update original remote feedback. Native summary evaluator integration not independently verified.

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

## V4 control flow

```mermaid
flowchart LR
 A[Load] --> B[Send five workers]
 B --> C[Reconcile]
 C -->|Mismatch| D[Reflect affected specialists]
 D --> C
 C -->|Compliant| E[Synthesize]
 E --> F[Validate]
 C -->|Exhausted| G[Escalate]
 F -->|Invalid| G
```
