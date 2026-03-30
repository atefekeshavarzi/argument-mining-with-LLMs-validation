# Layer 3 Relation Extractor

This is a first heuristic baseline for predicting relations between Layer 2 arguments.

Supported relation types:

- `support`
- `rebut`
- `undercut`

## Input

The script expects Layer 2-style JSON containing:

- `propositions`
- `arguments`

## Run

```bash
python3 /Users/atefeh/Documents/Playground/layer3_relation_extractor.py \
  --input-file /path/to/layer2_output.json
```

## Baseline logic

- `support` when one argument's claim appears as a premise in another argument
- `undercut` when the source claim contains evidence-attack language and overlaps with the target's premises
- `rebut` when the source and target claims overlap lexically and show conflicting polarity

This is only a baseline. It is meant to be inspected and improved, not treated as a final relation system.
