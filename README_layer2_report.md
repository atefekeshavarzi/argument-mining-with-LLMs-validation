# Layer 2 Evaluation Report

Before moving to Layer 3, it is useful to keep a checkpointed Layer 2 report.

This script runs:

- the small hand-built Layer 2 benchmark
- the XML-derived benchmark with rebuttals
- the XML-derived benchmark without rebuttals
- two key hard cases:
  - `micro_d08`
  - `micro_d10`

## Run

```bash
python3 /Users/atefeh/Documents/Playground/run_layer2_evaluation_report.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en
```

This prints the report and also writes:

- `/Users/atefeh/Documents/Playground/layer2_evaluation_report.json`

## Recommendation

Keep this report as your Layer 2 baseline before starting Layer 3, so later error analysis can distinguish:

- bad argument construction
- bad relation prediction
