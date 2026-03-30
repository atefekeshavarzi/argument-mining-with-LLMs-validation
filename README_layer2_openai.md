# Layer 2 OpenAI Extractor

This is an LLM-based version of Layer 2. It uses the OpenAI Responses API with Structured Outputs so the model returns JSON that matches the argument schema.

## Setup

```bash
export OPENAI_API_KEY=your_key_here
```

## Run on raw text

```bash
python3 /Users/atefeh/Documents/Playground/layer2_argument_extractor_openai.py \
  --text "Students already work and pay taxes. Therefore, they should be allowed to vote."
```

## Run on proposition JSON

```bash
python3 /Users/atefeh/Documents/Playground/layer2_argument_extractor_openai.py \
  --input-file /path/to/propositions.json
```

## Evaluate on the local benchmark

```bash
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_openai.py
python3 /Users/atefeh/Documents/Playground/evaluate_layer2_openai.py --show-mismatches
```

## Note

This LLM evaluator uses the same intrinsic Layer 2 setup as the heuristic evaluator: the model receives a proposition list, not raw text, so the score reflects Layer 2 reasoning rather than Layer 1 segmentation.
