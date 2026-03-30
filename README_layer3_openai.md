# Layer 3 OpenAI Relation Validator

This script validates the current heuristic Layer 3 relations with an OpenAI model.

It does not create new relations in this step.
It only checks each predicted relation and relabels it as:

- `support`
- `rebut`
- `undercut`
- `none`

By default, `none` does not delete the relation. The validator keeps the original heuristic label unless you pass `--allow-delete`.

## Setup

```bash
export OPENAI_API_KEY=your_key_here
```

## Workflow

1. Run the heuristic Layer 3 extractor and save its output.
2. Pass that JSON file to the validator.

## Example

```bash
python3 /Users/atefeh/Documents/Playground/layer3_relation_extractor.py \
  --input-file /path/to/layer2_output.json > /tmp/layer3_heuristic.json

python3 /Users/atefeh/Documents/Playground/layer3_relation_validator_openai.py \
  --input-file /tmp/layer3_heuristic.json

python3 /Users/atefeh/Documents/Playground/layer3_relation_validator_openai.py \
  --input-file /tmp/layer3_heuristic.json \
  --allow-delete
```

## Note

- Default behavior: preserve heuristic relations and only relabel them.
- Optional behavior with `--allow-delete`: remove relations relabeled as `none`.
