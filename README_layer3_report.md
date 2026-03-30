# Layer 3 Evaluation Report

This script checkpoints the current Layer 3 system.

It can run:

- heuristic Layer 3 baseline
- optional OpenAI validator without deletion
- optional OpenAI validator with deletion
- optional OpenAI suspicious-support corrector

## Run heuristic-only checkpoint

```bash
python3 /Users/atefeh/Documents/Playground/run_layer3_evaluation_report.py
```

## Run full checkpoint including OpenAI variants

```bash
python3 /Users/atefeh/Documents/Playground/run_layer3_evaluation_report.py \
  --include-openai
```

This writes:

- `/Users/atefeh/Documents/Playground/layer3_evaluation_report.json`

## Recommendation

Use this report to freeze the current best Layer 3 configuration before experimenting further.
