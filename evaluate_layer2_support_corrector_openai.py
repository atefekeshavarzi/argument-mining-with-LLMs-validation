#!/usr/bin/env python3
"""
Evaluate the suspicious-argument correction pass on the small Layer 2 benchmark.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def canonical_argument(argument):
    return str(argument["claim"]), tuple(sorted(str(item) for item in argument.get("premises", [])))


def score_sets(gold, predicted):
    tp = len(gold & predicted)
    precision = tp / len(predicted) if predicted else 1.0
    recall = tp / len(gold) if gold else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def run_pipeline(example, model, reasoning_effort):
    with NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        json.dump(
            {
                "text": example.get("text", ""),
                "propositions": example["propositions"],
                "arguments": example["arguments"],
            },
            handle,
            ensure_ascii=True,
            indent=2,
        )
        input_path = handle.name

    try:
        corrected_output = subprocess.check_output(
            [
                "python3",
                "/Users/atefeh/Documents/Playground/layer2_suspicious_argument_corrector_openai.py",
                "--input-file",
                input_path,
                "--model",
                model,
                "--reasoning-effort",
                reasoning_effort,
            ],
            text=True,
        )
        return json.loads(corrected_output)
    finally:
        Path(input_path).unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate suspicious Layer 2 correction")
    parser.add_argument(
        "--examples-file",
        default="/Users/atefeh/Documents/Playground/layer2_examples.json",
        help="Path to Layer 2 benchmark JSON",
    )
    parser.add_argument("--model", default="gpt-5.4", help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--show-mismatches", action="store_true")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    examples = json.loads(Path(args.examples_file).read_text(encoding="utf-8"))
    results = []

    for example in examples:
        predicted = run_pipeline(example, args.model, args.reasoning_effort)
        gold_arguments = {canonical_argument(argument) for argument in example["arguments"]}
        predicted_arguments = {canonical_argument(argument) for argument in predicted["arguments"]}
        precision, recall, f1 = score_sets(gold_arguments, predicted_arguments)
        results.append(
            {
                "id": example["id"],
                "gold_arguments": sorted(gold_arguments),
                "predicted_arguments": sorted(predicted_arguments),
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "exact_match": gold_arguments == predicted_arguments,
            }
        )

    exact_matches = sum(1 for result in results if result["exact_match"])
    summary = {
        "examples": len(results),
        "model": args.model,
        "reasoning_effort": args.reasoning_effort,
        "exact_match_examples": exact_matches,
        "exact_match_rate": round(exact_matches / len(results), 4),
        "argument_precision": round(sum(result["precision"] for result in results) / len(results), 4),
        "argument_recall": round(sum(result["recall"] for result in results) / len(results), 4),
        "argument_f1": round(sum(result["f1"] for result in results) / len(results), 4),
    }

    print(json.dumps(summary, ensure_ascii=True, indent=2))

    if args.show_mismatches:
        mismatches = [result for result in results if not result["exact_match"]]
        if mismatches:
            print("\nMismatch details:")
            print(json.dumps(mismatches, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
