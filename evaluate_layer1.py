#!/usr/bin/env python3
"""
Evaluate Layer 1 proposition extraction against Arg-Microtexts XML EDU spans.

This compares the extractor output to the gold EDU segmentation in the XML files.

Usage examples:
  python3 evaluate_layer1.py --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en
  python3 evaluate_layer1.py --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en --sample micro_d10
  python3 evaluate_layer1.py --corpus-dir /Users/atefeh/Desktop/arg-microtexts/corpus/en --mode normalize
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence, Tuple

from layer1_proposition_extractor import extract_propositions


@dataclass
class ExampleResult:
    doc_id: str
    gold_units: List[str]
    predicted_units: List[str]
    gold_boundaries: List[int]
    predicted_boundaries: List[int]
    same_text_after_normalization: bool
    semantic_precision: float
    semantic_recall: float
    semantic_f1: float


def normalize_for_boundary(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def normalize_for_semantics(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", text.lower())


def parse_gold_edus(xml_path: Path) -> List[str]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    edus = []
    for edu in root.findall("edu"):
        text = edu.text or ""
        edus.append(text.strip())
    return edus


def read_text(txt_path: Path) -> str:
    return txt_path.read_text(encoding="utf-8").strip()


def cumulative_boundaries(units: Sequence[str]) -> List[int]:
    boundaries = []
    total = 0
    for unit in units[:-1]:
        total += len(normalize_for_boundary(unit))
        boundaries.append(total)
    return boundaries


def boundaries_from_text(units: Sequence[str]) -> Tuple[str, List[int]]:
    normalized_units = [normalize_for_boundary(unit) for unit in units]
    joined = " ".join(normalized_units)
    boundaries = []
    total = 0
    for unit in normalized_units[:-1]:
        total += len(unit)
        boundaries.append(total)
        total += 1
    return joined, boundaries


def score_boundaries(gold: Sequence[int], pred: Sequence[int]) -> Tuple[float, float, float]:
    gold_set = set(gold)
    pred_set = set(pred)
    tp = len(gold_set & pred_set)
    precision = tp / len(pred_set) if pred_set else 1.0
    recall = tp / len(gold_set) if gold_set else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def cosine_similarity(left_tokens: Sequence[str], right_tokens: Sequence[str]) -> float:
    if not left_tokens or not right_tokens:
        return 0.0

    left_counts = {}
    right_counts = {}
    for token in left_tokens:
        left_counts[token] = left_counts.get(token, 0) + 1
    for token in right_tokens:
        right_counts[token] = right_counts.get(token, 0) + 1

    shared = set(left_counts) & set(right_counts)
    numerator = sum(left_counts[token] * right_counts[token] for token in shared)
    left_norm = math.sqrt(sum(count * count for count in left_counts.values()))
    right_norm = math.sqrt(sum(count * count for count in right_counts.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def mean_best_similarity(source_units: Sequence[str], target_units: Sequence[str]) -> float:
    if not source_units:
        return 1.0
    if not target_units:
        return 0.0

    target_tokens = [normalize_for_semantics(unit) for unit in target_units]
    scores = []
    for source_unit in source_units:
        source_tokens = normalize_for_semantics(source_unit)
        best = max(cosine_similarity(source_tokens, target) for target in target_tokens)
        scores.append(best)
    return sum(scores) / len(scores)


def score_semantics(gold_units: Sequence[str], pred_units: Sequence[str]) -> Tuple[float, float, float]:
    precision = mean_best_similarity(pred_units, gold_units)
    recall = mean_best_similarity(gold_units, pred_units)
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def evaluate_document(txt_path: Path, xml_path: Path, mode: str, style: str) -> ExampleResult:
    text = read_text(txt_path)
    gold_units = parse_gold_edus(xml_path)
    predicted_units = extract_propositions(text, mode=mode, style=style)

    gold_joined, gold_boundaries = boundaries_from_text(gold_units)
    pred_joined, predicted_boundaries = boundaries_from_text(predicted_units)
    semantic_precision, semantic_recall, semantic_f1 = score_semantics(gold_units, predicted_units)

    return ExampleResult(
        doc_id=txt_path.stem,
        gold_units=gold_units,
        predicted_units=predicted_units,
        gold_boundaries=gold_boundaries,
        predicted_boundaries=predicted_boundaries,
        same_text_after_normalization=gold_joined == pred_joined,
        semantic_precision=semantic_precision,
        semantic_recall=semantic_recall,
        semantic_f1=semantic_f1,
    )


def iter_document_pairs(corpus_dir: Path, sample: str | None) -> List[Tuple[Path, Path]]:
    if sample:
        txt_path = corpus_dir / f"{sample}.txt"
        xml_path = corpus_dir / f"{sample}.xml"
        if not txt_path.exists() or not xml_path.exists():
            raise FileNotFoundError(f"Missing pair for sample '{sample}'")
        return [(txt_path, xml_path)]

    txt_paths = sorted(corpus_dir.glob("*.txt"))
    pairs = []
    for txt_path in txt_paths:
        xml_path = txt_path.with_suffix(".xml")
        if xml_path.exists():
            pairs.append((txt_path, xml_path))
    return pairs


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Layer 1 proposition extraction")
    parser.add_argument("--corpus-dir", required=True, help="Path to corpus/en")
    parser.add_argument("--sample", help="Single document id, e.g. micro_d10")
    parser.add_argument(
        "--mode",
        choices=["preserve", "normalize"],
        default="preserve",
        help="Extractor mode to evaluate",
    )
    parser.add_argument(
        "--style",
        choices=["baseline", "corpus"],
        default="baseline",
        help="Segmentation strategy to evaluate",
    )
    parser.add_argument(
        "--show-mismatches",
        action="store_true",
        help="Print unit-level details for all documents with mismatches",
    )
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    pairs = iter_document_pairs(corpus_dir, args.sample)
    if not pairs:
        raise FileNotFoundError(f"No .txt/.xml pairs found in {corpus_dir}")

    results = [evaluate_document(txt_path, xml_path, mode=args.mode, style=args.style) for txt_path, xml_path in pairs]

    exact_text_matches = 0
    exact_unit_matches = 0
    total_gold_units = 0
    total_pred_units = 0
    all_gold_boundaries: List[int] = []
    all_pred_boundaries: List[int] = []
    semantic_precisions: List[float] = []
    semantic_recalls: List[float] = []
    semantic_f1s: List[float] = []

    mismatch_reports = []

    for result in results:
        same_text = result.same_text_after_normalization
        same_units = result.gold_units == result.predicted_units

        if same_text:
            exact_text_matches += 1
        if same_units:
            exact_unit_matches += 1

        total_gold_units += len(result.gold_units)
        total_pred_units += len(result.predicted_units)
        all_gold_boundaries.extend(result.gold_boundaries)
        all_pred_boundaries.extend(result.predicted_boundaries)
        semantic_precisions.append(result.semantic_precision)
        semantic_recalls.append(result.semantic_recall)
        semantic_f1s.append(result.semantic_f1)

        if args.show_mismatches and not same_units:
            mismatch_reports.append(
                {
                    "doc_id": result.doc_id,
                    "same_text_after_normalization": same_text,
                    "semantic_precision": round(result.semantic_precision, 4),
                    "semantic_recall": round(result.semantic_recall, 4),
                    "semantic_f1": round(result.semantic_f1, 4),
                    "gold_units": result.gold_units,
                    "predicted_units": result.predicted_units,
                }
            )

    precision, recall, f1 = score_boundaries(all_gold_boundaries, all_pred_boundaries)

    summary = {
        "documents": len(results),
        "mode": args.mode,
        "style": args.style,
        "exact_unit_match_documents": exact_unit_matches,
        "exact_unit_match_rate": round(exact_unit_matches / len(results), 4),
        "same_text_after_normalization_documents": exact_text_matches,
        "same_text_after_normalization_rate": round(exact_text_matches / len(results), 4),
        "gold_unit_count": total_gold_units,
        "predicted_unit_count": total_pred_units,
        "boundary_precision": round(precision, 4),
        "boundary_recall": round(recall, 4),
        "boundary_f1": round(f1, 4),
        "semantic_precision": round(sum(semantic_precisions) / len(semantic_precisions), 4),
        "semantic_recall": round(sum(semantic_recalls) / len(semantic_recalls), 4),
        "semantic_f1": round(sum(semantic_f1s) / len(semantic_f1s), 4),
    }

    print(json.dumps(summary, ensure_ascii=True, indent=2))

    if mismatch_reports:
        print("\nMismatch details:")
        print(json.dumps(mismatch_reports, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
