#!/usr/bin/env python3
"""
Evaluate the OpenAI-backed Layer 3 validator on the local Layer 3 benchmark.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def canonical_relation(relation):
    return relation["source"], relation["target"], relation["type"]


def score_sets(gold, predicted):
    tp = len(gold & predicted)
    precision = tp / len(predicted) if predicted else 1.0
    recall = tp / len(gold) if gold else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def run_pipeline(example, model, reasoning_effort, allow_delete):
    with NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        json.dump(
            {
                "propositions": example["propositions"],
                "arguments": example["arguments"],
            },
            handle,
            ensure_ascii=True,
            indent=2,
        )
        input_path = handle.name

    with NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        heuristic_path = handle.name

    try:
        heuristic_output = subprocess.check_output(
            [
                "python3",
                "/Users/atefeh/Documents/Playground/layer3_relation_extractor.py",
                "--input-file",
                input_path,
            ],
            text=True,
        )
        Path(heuristic_path).write_text(heuristic_output, encoding="utf-8")

        validated_output = subprocess.check_output(
            [
                "python3",
                "/Users/atefeh/Documents/Playground/layer3_relation_validator_openai.py",
                "--input-file",
                heuristic_path,
                "--model",
                model,
                "--reasoning-effort",
                reasoning_effort,
                *([] if not allow_delete else ["--allow-delete"]),
            ],
            text=True,
        )
        return json.loads(validated_output)
    finally:
        Path(input_path).unlink(missing_ok=True)
        Path(heuristic_path).unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate OpenAI Layer 3 validation")
    parser.add_argument(
        "--examples-file",
        default="/Users/atefeh/Documents/Playground/layer3_examples.json",
        help="Path to Layer 3 benchmark JSON",
    )
    parser.add_argument("--model", default="gpt-5.4", help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    parser.add_argument(
        "--allow-delete",
        action="store_true",
        help="Allow the validator to remove relations relabeled as none",
    )
    parser.add_argument("--show-mismatches", action="store_true")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    examples = json.loads(Path(args.examples_file).read_text(encoding="utf-8"))
    results = []

    for example in examples:
        predicted = run_pipeline(example, args.model, args.reasoning_effort, args.allow_delete)
        gold_relations = {canonical_relation(relation) for relation in example["relations"]}
        predicted_relations = {canonical_relation(relation) for relation in predicted["relations"]}
        precision, recall, f1 = score_sets(gold_relations, predicted_relations)
        results.append(
            {
                "id": example["id"],
                "gold_relations": sorted(gold_relations),
                "predicted_relations": sorted(predicted_relations),
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "exact_match": gold_relations == predicted_relations,
            }
        )

    exact_matches = sum(1 for result in results if result["exact_match"])
    summary = {
        "examples": len(results),
        "model": args.model,
        "reasoning_effort": args.reasoning_effort,
        "allow_delete": args.allow_delete,
        "exact_match_examples": exact_matches,
        "exact_match_rate": round(exact_matches / len(results), 4),
        "relation_precision": round(sum(result["precision"] for result in results) / len(results), 4),
        "relation_recall": round(sum(result["recall"] for result in results) / len(results), 4),
        "relation_f1": round(sum(result["f1"] for result in results) / len(results), 4),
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
