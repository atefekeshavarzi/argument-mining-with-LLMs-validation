# Layer 2 XML Evaluation

This evaluator derives Layer 2-style gold arguments from the Arg-Microtexts XML files.

## Conversion policy

- `seg` maps each `edu` text to an `adu`
- `sup(src, trg)` becomes a local argument with:
  - claim = `trg`
  - premise = `src`
- multiple `sup` edges into the same target are merged into one argument
- optionally, `reb(src, trg)` can be converted into a standalone explicit opposing argument

This is a Layer 2 approximation of the graph annotation. It is not identical to the full XML graph.

## Run on one document

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_from_xml.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en \
  --sample micro_d08 \
  --include-rebuttals \
  --show-mismatches
```

## Run on the corpus

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_from_xml.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en \
  --include-rebuttals
```

## Recommendation

Use this evaluator to expand Layer 2 beyond the small hand-built benchmark before moving on to Layer 3.
