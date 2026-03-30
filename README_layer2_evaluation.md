# Layer 2 Evaluation

Layer 2 evaluation uses a small hand-built benchmark of proposition lists and gold argument objects.

## Important input note

For Layer 2, the evaluation input is a set of propositions.

That means:

- Layer 1 output can be used as input to Layer 2 in the full pipeline.
- But for evaluation of Layer 2 itself, it is often better to provide gold or fixed propositions directly.

Why:

- This isolates Layer 2 from Layer 1 errors.
- If Layer 1 makes a segmentation mistake, you do not want that to hide whether Layer 2 is doing the right claim/premise reasoning.

So there are two useful evaluation modes:

1. `Intrinsic Layer 2 evaluation`
Input: proposition list
Goal: evaluate argument construction only

2. `Pipeline evaluation`
Input: raw text
Goal: evaluate Layer 1 + Layer 2 together

This script currently does the first one.

## Run

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer2.py
python3 /Users/atefeh/Documents/Playground/evaluate_layer2.py --show-mismatches
python3 /Users/atefeh/Documents/Playground/evaluate_layer2.py --strategy pairwise --show-mismatches
```
