# Layer 2 Suspicious Argument Corrector

This OpenAI-based pass targets only suspicious Layer 2 arguments.

An argument is considered suspicious when it has:

- many premises
- or counter-marked material mixed into its premises

The model can either:

- keep the argument
- replace it with one or more better arguments

## Example

```bash
python3 /Users/atefeh/Documents/Playground/layer2_suspicious_argument_corrector_openai.py \
  --input-file /path/to/layer2_output.json
```

## Benchmark

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_support_corrector_openai.py
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_support_corrector_openai.py --show-mismatches
```
