#!/usr/bin/env python3
"""
Derive Layer 2 gold arguments from Arg-Microtexts XML and evaluate the
heuristic Layer 2 extractor against them.

Conversion policy:
- `seg` maps EDU text to ADU ids
- `sup(src_adu, trg_adu)` becomes a local argument where `trg_adu` is the claim
  and `src_adu` is a premise
- multiple `sup` edges into the same target are merged into one argument
- `reb(src_adu, trg_adu)` is kept as a standalone explicit opposing argument
  with no premises, unless that ADU already appears as a supporting claim
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

from layer2_argument_extractor import build_output as build_layer2_output


def canonical_argument(argument: Dict[str, object]) -> Tuple[str, Tuple[str, ...]]:
    claim = str(argument["claim"])
    premises = tuple(sorted(str(item) for item in argument.get("premises", [])))
    return claim, premises


def score_sets(gold: Set[Tuple[str, Tuple[str, ...]]], predicted: Set[Tuple[str, Tuple[str, ...]]]) -> Tuple[float, float, float]:
    tp = len(gold & predicted)
    precision = tp / len(predicted) if predicted else 1.0
    recall = tp / len(gold) if gold else 1.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return precision, recall, f1


def parse_xml_graph(xml_path: Path) -> Dict[str, object]:
    tree = ET.parse(xml_path)
    root = tree.getroot()

    edu_texts: Dict[str, str] = {}
    adu_types: Dict[str, str] = {}
    edges: List[Dict[str, str]] = []

    for edu in root.findall("edu"):
        edu_texts[edu.attrib["id"]] = (edu.text or "").strip()
    for adu in root.findall("adu"):
        adu_types[adu.attrib["id"]] = adu.attrib.get("type", "")
    for edge in root.findall("edge"):
        edges.append(
            {
                "id": edge.attrib["id"],
                "src": edge.attrib["src"],
                "trg": edge.attrib["trg"],
                "type": edge.attrib["type"],
            }
        )

    return {"edu_texts": edu_texts, "adu_types": adu_types, "edges": edges}


def derive_propositions(graph: Dict[str, object]) -> Tuple[List[Dict[str, str]], Dict[str, str]]:
    edu_texts: Dict[str, str] = graph["edu_texts"]  # type: ignore[assignment]
    edges: List[Dict[str, str]] = graph["edges"]  # type: ignore[assignment]

    seg_edges = [edge for edge in edges if edge["type"] == "seg"]
    seg_edges.sort(key=lambda edge: edge["src"])

    propositions: List[Dict[str, str]] = []
    adu_to_prop: Dict[str, str] = {}

    for index, edge in enumerate(seg_edges, start=1):
        prop_id = f"p{index}"
        propositions.append({"id": prop_id, "text": edu_texts[edge["src"]]})
        adu_to_prop[edge["trg"]] = prop_id

    return propositions, adu_to_prop


def derive_gold_arguments(graph: Dict[str, object], adu_to_prop: Dict[str, str], include_rebuttals: bool) -> List[Dict[str, object]]:
    edges: List[Dict[str, str]] = graph["edges"]  # type: ignore[assignment]

    edge_by_id = {edge["id"]: edge for edge in edges}
    support_map: Dict[str, List[str]] = {}
    rebuttal_sources: Set[str] = set()

    for edge in edges:
        edge_type = edge["type"]
        src = edge["src"]
        trg = edge["trg"]

        if edge_type == "sup" and src in adu_to_prop and trg in adu_to_prop:
            support_map.setdefault(trg, []).append(src)
        elif edge_type == "add" and src in adu_to_prop and trg in edge_by_id:
            target_edge = edge_by_id[trg]
            if target_edge["type"] == "sup" and target_edge["trg"] in adu_to_prop:
                support_map.setdefault(target_edge["trg"], []).append(src)
        elif edge_type == "reb" and include_rebuttals and src in adu_to_prop and trg in adu_to_prop:
            rebuttal_sources.add(src)

    arguments: List[Dict[str, object]] = []
    next_argument_id = 1
    used_claim_adus = set()

    for claim_adu, premise_adus in sorted(support_map.items()):
        claim_prop = adu_to_prop[claim_adu]
        premise_props = [adu_to_prop[premise_adu] for premise_adu in premise_adus]
        arguments.append({"id": f"a{next_argument_id}", "claim": claim_prop, "premises": premise_props})
        used_claim_adus.add(claim_adu)
        next_argument_id += 1

    for rebuttal_adu in sorted(rebuttal_sources):
        if rebuttal_adu in used_claim_adus:
            continue
        arguments.append({"id": f"a{next_argument_id}", "claim": adu_to_prop[rebuttal_adu], "premises": []})
        next_argument_id += 1

    return arguments


def build_example_from_xml(xml_path: Path, include_rebuttals: bool) -> Dict[str, object]:
    graph = parse_xml_graph(xml_path)
    propositions, adu_to_prop = derive_propositions(graph)
    arguments = derive_gold_arguments(graph, adu_to_prop, include_rebuttals=include_rebuttals)
    text = " ".join(proposition["text"] for proposition in propositions)

    return {
        "id": xml_path.stem,
        "text": text,
        "propositions": propositions,
        "arguments": arguments,
    }


def iter_xml_paths(corpus_dir: Path, sample: str | None) -> List[Path]:
    if sample:
        xml_path = corpus_dir / f"{sample}.xml"
        if not xml_path.exists():
            raise FileNotFoundError(f"Missing XML for sample '{sample}'")
        return [xml_path]
    return sorted(corpus_dir.glob("*.xml"))


def evaluate_example(example: Dict[str, object], strategy: str) -> Dict[str, object]:
    predicted = build_layer2_output(
        {"text": example["text"], "propositions": example["propositions"]},
        strategy=strategy,
    )

    gold_arguments = {canonical_argument(argument) for argument in example["arguments"]}
    predicted_arguments = {canonical_argument(argument) for argument in predicted["arguments"]}
    precision, recall, f1 = score_sets(gold_arguments, predicted_arguments)

    return {
        "id": example["id"],
        "gold_arguments": sorted(gold_arguments),
        "predicted_arguments": sorted(predicted_arguments),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "exact_match": gold_arguments == predicted_arguments,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Layer 2 against XML-derived gold")
    parser.add_argument("--corpus-dir", required=True, help="Path to corpus/en")
    parser.add_argument("--sample", help="Single document id, e.g. micro_d08")
    parser.add_argument(
        "--strategy",
        choices=["chain", "pairwise"],
        default="chain",
        help="Layer 2 extraction strategy to evaluate",
    )
    parser.add_argument(
        "--include-rebuttals",
        action="store_true",
        help="Keep rebuttal-source ADUs as standalone arguments in the gold conversion",
    )
    parser.add_argument(
        "--show-mismatches",
        action="store_true",
        help="Print document-level mismatches",
    )
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    xml_paths = iter_xml_paths(corpus_dir, args.sample)
    examples = [build_example_from_xml(xml_path, include_rebuttals=args.include_rebuttals) for xml_path in xml_paths]

    # Ignore documents that do not yield any Layer 2-style gold arguments.
    examples = [example for example in examples if example["arguments"]]
    if not examples:
        raise ValueError("No XML files produced Layer 2-style gold arguments under the current conversion")

    results = [evaluate_example(example, strategy=args.strategy) for example in examples]
    exact_matches = sum(1 for result in results if result["exact_match"])

    summary = {
        "documents": len(results),
        "strategy": args.strategy,
        "include_rebuttals": args.include_rebuttals,
        "exact_match_documents": exact_matches,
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
