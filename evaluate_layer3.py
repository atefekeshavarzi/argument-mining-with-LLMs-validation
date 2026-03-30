#!/usr/bin/env python3
"""
Evaluate Layer 3 relation extraction on a small hand-built benchmark.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

from layer3_relation_extractor import build_relations


def canonical_relation(relation: Dict[str, str]) -> Tuple[str, str, str]:
    return relation["source"], relation["target"], relation["type"]


def score_sets(gold: Set[Tuple[str, str, str]], predicted: Set[Tuple[str, str, str]]) -> Dict[str, float]:
    tp = len(gold & predicted)
    precision = tp / len(predicted) if predicted else 1.0
    recall = tp / len(gold) if gold else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1}


def evaluate_example(example: Dict[str, object]) -> Dict[str, object]:
    payload = {
        "propositions": example["propositions"],
        "arguments": example["arguments"],
    }
    predicted = build_relations(payload)
    gold_relations = {canonical_relation(relation) for relation in example["relations"]}
    predicted_relations = {canonical_relation(relation) for relation in predicted["relations"]}
    scores = score_sets(gold_relations, predicted_relations)
    return {
        "id": example["id"],
        "gold_relations": sorted(gold_relations),
        "predicted_relations": sorted(predicted_relations),
        "precision": scores["precision"],
        "recall": scores["recall"],
        "f1": scores["f1"],
        "exact_match": gold_relations == predicted_relations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Layer 3 relation extraction")
    parser.add_argument(
        "--examples-file",
        default="/Users/atefeh/Documents/Playground/layer3_examples.json",
        help="Path to Layer 3 benchmark JSON",
    )
    parser.add_argument(
        "--show-mismatches",
        action="store_true",
        help="Print example-level mismatches",
    )
    args = parser.parse_args()

    examples = json.loads(Path(args.examples_file).read_text(encoding="utf-8"))
    results = [evaluate_example(example) for example in examples]

    exact_matches = sum(1 for result in results if result["exact_match"])
    precisions = [result["precision"] for result in results]
    recalls = [result["recall"] for result in results]
    f1s = [result["f1"] for result in results]

    summary = {
        "examples": len(results),
        "exact_match_examples": exact_matches,
        "exact_match_rate": round(exact_matches / len(results), 4),
        "relation_precision": round(sum(precisions) / len(precisions), 4),
        "relation_recall": round(sum(recalls) / len(recalls), 4),
        "relation_f1": round(sum(f1s) / len(f1s), 4),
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
