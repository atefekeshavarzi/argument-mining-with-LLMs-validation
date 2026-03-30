# Layer 1 Evaluation

This evaluator compares the Layer 1 extractor output to the gold `edu` segments in the Arg-Microtexts XML files.

## Gold target

- Use the `.txt` file as input text.
- Use the ordered `<edu>` elements in the matching `.xml` file as the gold proposition units.

## Run on one document

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer1.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en \
  --sample micro_d10 \
  --show-mismatches
```

## Run on the whole corpus

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer1.py \
  --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en \
  --show-mismatches
```

## Metrics

- `exact_unit_match_rate`: predicted units exactly match the gold EDU texts
- `same_text_after_normalization_rate`: gold and predicted units reconstruct the same normalized text
- `boundary_precision`, `boundary_recall`, `boundary_f1`: segmentation boundary metrics

## Recommendation

Evaluate `preserve` mode first. If segmentation looks reasonable but exact matches are low, inspect mismatches before changing the extractor.
