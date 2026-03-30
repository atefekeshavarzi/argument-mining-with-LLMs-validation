#!/usr/bin/env python3
"""
Evaluate Layer 2 argument extraction against a small hand-built benchmark.

The benchmark contains proposition lists plus gold argument objects.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

from layer2_argument_extractor import build_output


def canonical_argument(argument: Dict[str, object]) -> Tuple[str, Tuple[str, ...]]:
    claim = str(argument["claim"])
    premises = tuple(sorted(str(premise) for premise in argument.get("premises", [])))
    return claim, premises


def score_sets(gold: Set[Tuple[str, Tuple[str, ...]]], predicted: Set[Tuple[str, Tuple[str, ...]]]) -> Dict[str, float]:
    tp = len(gold & predicted)
    precision = tp / len(predicted) if predicted else 1.0
    recall = tp / len(gold) if gold else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def evaluate_example(example: Dict[str, object], strategy: str) -> Dict[str, object]:
    payload = {
        "text": example["text"],
        "propositions": example["propositions"],
    }
    predicted = build_output(payload, strategy=strategy)

    gold_arguments = {canonical_argument(argument) for argument in example["arguments"]}
    predicted_arguments = {canonical_argument(argument) for argument in predicted["arguments"]}
    scores = score_sets(gold_arguments, predicted_arguments)

    return {
        "id": example["id"],
        "gold_arguments": sorted(gold_arguments),
        "predicted_arguments": sorted(predicted_arguments),
        "precision": scores["precision"],
        "recall": scores["recall"],
        "f1": scores["f1"],
        "exact_match": gold_arguments == predicted_arguments,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Layer 2 argument extraction")
    parser.add_argument(
        "--examples-file",
        default="/Users/atefeh/Documents/Playground/layer2_examples.json",
        help="Path to the Layer 2 benchmark JSON",
    )
    parser.add_argument(
        "--strategy",
        choices=["chain", "pairwise"],
        default="chain",
        help="Layer 2 extraction strategy",
    )
    parser.add_argument(
        "--show-mismatches",
        action="store_true",
        help="Print example-level mismatches",
    )
    args = parser.parse_args()

    examples = json.loads(Path(args.examples_file).read_text(encoding="utf-8"))
    results = [evaluate_example(example, strategy=args.strategy) for example in examples]

    exact_matches = sum(1 for result in results if result["exact_match"])
    precisions = [result["precision"] for result in results]
    recalls = [result["recall"] for result in results]
    f1s = [result["f1"] for result in results]

    summary = {
        "examples": len(results),
        "strategy": args.strategy,
        "exact_match_examples": exact_matches,
        "exact_match_rate": round(exact_matches / len(results), 4),
        "argument_precision": round(sum(precisions) / len(precisions), 4),
        "argument_recall": round(sum(recalls) / len(recalls), 4),
        "argument_f1": round(sum(f1s) / len(f1s), 4),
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
