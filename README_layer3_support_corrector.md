# Layer 3 Suspicious Support Corrector

This OpenAI-based pass targets only suspicious heuristic `support` relations.

A support relation is considered suspicious when:

- the source claim is not directly reused as a premise in the target argument

For each suspicious support edge, the model may:

- keep it as support
- reverse the support direction
- relabel it as `rebut`
- relabel it as `undercut`
- drop it

## Example

```bash
python3 /Users/atefeh/Documents/Playground/layer3_relation_extractor.py \
  --input-file /path/to/layer2_output.json > /tmp/layer3_heuristic.json

python3 /Users/atefeh/Documents/Playground/layer3_suspicious_support_corrector_openai.py \
  --input-file /tmp/layer3_heuristic.json
```

## Benchmark

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer3_support_corrector_openai.py
python3 /Users/atefeh/Documents/Playground/evaluate_layer3_support_corrector_openai.py --show-mismatches
```
