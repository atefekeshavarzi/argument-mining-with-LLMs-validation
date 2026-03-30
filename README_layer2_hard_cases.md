# Layer 2 Hard Cases

This small dev set is built from real Arg-Microtexts XML files and is meant to
stress the current Layer 2 extractor on the corpus phenomena it still misses.

## Build the dev set

```bash
python3 /Users/atefeh/Documents/Playground/build_layer2_hard_cases.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en \
  --include-rebuttals
```

This writes:

- `/Users/atefeh/Documents/Playground/layer2_hard_cases.json`

## Inspect the cases

```bash
python3 /Users/atefeh/Documents/Playground/inspect_layer2_cases.py \
  /Users/atefeh/Documents/Playground/layer2_hard_cases.json

python3 /Users/atefeh/Documents/Playground/inspect_layer2_cases.py \
  /Users/atefeh/Documents/Playground/layer2_hard_cases.json \
  --case-id micro_d08
```

## Suggested workflow

1. Build the hard-case set from XML.
2. Inspect 3-5 cases at a time.
3. Refine `layer2_argument_extractor.py` against these cases.
4. Re-run both:
   - `evaluate_layer2.py`
   - `evaluate_layer2_from_xml.py`

This gives a much better development loop than using only the tiny hand-built benchmark.
