# Phase 11 — Baseline evaluation

[Back to README](../README.md)

## Objective

Establish reproducible V3 quality and performance benchmarks.

## Concepts covered

Datasets, deterministic evaluators, LLM judge, micro/macro metrics, cached rejudging.

## Implementation

Register fingerprinted development dataset. Evaluate decisions, exact policy sets, evidence IDs, compliance and validation. Refine judge to include policy catalog and unknown-value semantics; rejudge cached outputs without rerunning workflows. Freeze v2-policy-aware judge for comparison.

## Key files

- `app/evaluation/dataset_manager.py`
- `app/evaluation/evaluation_target.py`
- `app/evaluation/deterministic_evaluators.py`
- `app/evaluation/judge_evaluator.py`
- `examples/run_evaluation.py`
- `examples/refine_evaluation.py`
- `examples/analyze_evaluation_traces.py`

## Reproduction / inspection

```bash
python -m examples.run_evaluation --dataset-file data/evaluation/release_evaluation_dataset.json
```

## Observed results

30/30 completed, decision and policy F1 1.0; 547 LLM calls, 322 tools, 654039 tokens, $0.377460, mean 19.781s, P95 40.459s. Rejudged explanation 0.9083 and groundedness 1.0.

## Lessons and limitations

Judge changes affect scores independently of application quality. No human calibration; synthetic cases only.
