# Layer 2 Argument Extractor

This is a heuristic Layer 2 prototype that builds argument objects from proposition units.

It supports:

- raw text input
- proposition JSON input
- subarguments, where a proposition may be both a claim and a premise

## Output shape

```json
{
  "propositions": [
    {"id": "p1", "text": "...", "roles": ["premise"]},
    {"id": "p2", "text": "...", "roles": ["claim", "premise"]},
    {"id": "p3", "text": "...", "roles": ["claim"]}
  ],
  "arguments": [
    {"id": "a1", "claim": "p2", "premises": ["p1"]},
    {"id": "a2", "claim": "p3", "premises": ["p2"]}
  ]
}
```

## Run on raw text

```bash
python3 /Users/atefeh/Documents/Playground/layer2_argument_extractor.py \
  --text "Students already work and pay taxes. Therefore, they should be allowed to vote."
```

## Run on proposition JSON

```bash
python3 /Users/atefeh/Documents/Playground/layer2_argument_extractor.py \
  --input-file /path/to/propositions.json
```

## Strategies

- `chain`: prefer intermediate claims and subargument chains
- `pairwise`: attach each likely claim to the immediately previous proposition

## Note

This is a baseline for transparent experimentation. It does not yet predict support versus attack relations.
