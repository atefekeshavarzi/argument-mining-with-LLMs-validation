#!/usr/bin/env python3
"""
Evaluate the OpenAI-backed Layer 2 extractor against the local benchmark.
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


def run_extractor(example, model, reasoning_effort):
    with NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        json.dump({"propositions": example["propositions"]}, handle, ensure_ascii=True, indent=2)
        temp_path = handle.name

    try:
        command = [
            "python3",
            "/Users/atefeh/Documents/Playground/layer2_argument_extractor_openai.py",
            "--input-file",
            temp_path,
            "--model",
            model,
            "--reasoning-effort",
            reasoning_effort,
        ]
        output = subprocess.check_output(command, text=True)
        return json.loads(output)
    finally:
        Path(temp_path).unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate OpenAI-backed Layer 2 extractor")
    parser.add_argument(
        "--examples-file",
        default="/Users/atefeh/Documents/Playground/layer2_examples.json",
        help="Path to Layer 2 examples JSON",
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
        predicted = run_extractor(example, args.model, args.reasoning_effort)
        gold_set = {canonical_argument(argument) for argument in example["arguments"]}
        predicted_set = {canonical_argument(argument) for argument in predicted["arguments"]}
        precision, recall, f1 = score_sets(gold_set, predicted_set)
        results.append(
            {
                "id": example["id"],
                "gold_arguments": sorted(gold_set),
                "predicted_arguments": sorted(predicted_set),
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "exact_match": gold_set == predicted_set,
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
