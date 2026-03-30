# Layer 1 Proposition Extractor

This is a small rule-based prototype for the first layer of the pipeline.

It takes a short paragraph and returns proposition units as JSON.

## Behavior

- `preserve` mode keeps original wording as much as possible.
- `normalize` mode allows small safe rewrites for readability.

Example input:

```text
The plan is expensive, and it will not work.
```

`preserve` output:

```json
{
  "propositions": [
    {"id": "p1", "text": "The plan is expensive."},
    {"id": "p2", "text": "it will not work."}
  ]
}
```

`normalize` output:

```json
{
  "propositions": [
    {"id": "p1", "text": "The plan is expensive."},
    {"id": "p2", "text": "The plan will not work."}
  ]
}
```

## Run

```bash
python3 /Users/atefeh/Documents/Playground/layer1_proposition_extractor.py "The plan is expensive, and it will not work."
python3 /Users/atefeh/Documents/Playground/layer1_proposition_extractor.py --mode normalize "The plan is expensive, and it will not work."
```

## Note

For research use, I recommend treating normalization as optional and recording which mode was used.
