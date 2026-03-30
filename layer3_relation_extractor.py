#!/usr/bin/env python3
"""
Layer 3 prototype: extract relations between arguments.

This baseline works from Layer 2 argument objects and predicts:
- support
- rebut
- undercut
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from layer2_argument_extractor import build_output as build_layer2_output


UNDERCUT_MARKERS = (
    "not reliable",
    "not sufficient",
    "no evidence",
    "not proven",
    "biased",
    "unreliable",
    "does not prove",
    "does not show",
    "has not been demonstrated",
)

NEGATIVE_MARKERS = (
    "not",
    "no",
    "never",
    "harm",
    "unfair",
    "wrong",
    "bad",
    "worse",
    "declining",
    "step back",
    "immature",
)

NORMATIVE_MARKERS = (
    "should",
    "must",
    "ought to",
    "need to",
    "has to",
)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def content_tokens(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", normalize_text(text))


def load_payload(args: argparse.Namespace) -> Dict[str, object]:
    if args.input_file:
        return json.loads(Path(args.input_file).read_text(encoding="utf-8"))
    if args.text:
        layer2 = build_layer2_output(
            {
                "text": args.text,
                "propositions": [],
            },
            strategy="chain",
        )
        return layer2
    raise ValueError("Provide either --input-file or --text")


def proposition_map(payload: Dict[str, object]) -> Dict[str, str]:
    propositions = payload.get("propositions", [])
    return {proposition["id"]: proposition["text"] for proposition in propositions}


def claim_text(argument: Dict[str, object], prop_map: Dict[str, str]) -> str:
    return prop_map.get(argument["claim"], "")


def premise_texts(argument: Dict[str, object], prop_map: Dict[str, str]) -> List[str]:
    return [prop_map.get(premise_id, "") for premise_id in argument.get("premises", [])]


def shared_claim_premise(source: Dict[str, object], target: Dict[str, object]) -> bool:
    return source["claim"] in target.get("premises", [])


def is_counter_marked(text: str) -> bool:
    lowered = normalize_text(text)
    return lowered.startswith(("although", "however", "but", "yet", "despite", "granted"))


def is_standalone(argument: Dict[str, object]) -> bool:
    return len(argument.get("premises", [])) == 0


def has_undercut_signal(text: str) -> bool:
    lowered = normalize_text(text)
    return any(marker in lowered for marker in UNDERCUT_MARKERS)


def has_negative_signal(text: str) -> bool:
    lowered = normalize_text(text)
    return any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in NEGATIVE_MARKERS)


def has_normative_signal(text: str) -> bool:
    lowered = normalize_text(text)
    return any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in NORMATIVE_MARKERS)


def lexical_overlap(left: str, right: str) -> int:
    return len(set(content_tokens(left)) & set(content_tokens(right)))


def classify_relation(
    source: Dict[str, object],
    target: Dict[str, object],
    prop_map: Dict[str, str],
) -> str | None:
    source_claim = claim_text(source, prop_map)
    target_claim = claim_text(target, prop_map)
    target_premises = premise_texts(target, prop_map)

    if shared_claim_premise(source, target):
        return "support"

    if has_undercut_signal(source_claim):
        overlap = max((lexical_overlap(source_claim, premise) for premise in target_premises), default=0)
        if overlap > 0:
            return "undercut"

    # A reasoned argument often supports a final evaluative/policy claim.
    if source.get("premises") and is_standalone(target):
        premise_overlap = max((lexical_overlap(premise, target_claim) for premise in target_premises), default=0)
        source_target_overlap = lexical_overlap(source_claim, target_claim)
        if has_normative_signal(source_claim) and not has_undercut_signal(source_claim):
            if not is_counter_marked(source_claim) and (source_target_overlap > 0 or premise_overlap > 0):
                return "support"

    claim_overlap = lexical_overlap(source_claim, target_claim)
    source_negative = has_negative_signal(source_claim)
    target_negative = has_negative_signal(target_claim)

    # Standalone counter-considerations or negative arguments often rebut a
    # supported or normative target, even when lexical overlap is weak.
    if is_standalone(source) and (source_negative or is_counter_marked(source_claim)):
        if (target.get("premises") or has_normative_signal(target_claim)) and not target_negative:
            return "rebut"

    if claim_overlap > 0 and source_negative and not target_negative:
        return "rebut"

    if has_normative_signal(source_claim) and has_normative_signal(target_claim) and claim_overlap > 0:
        if source_negative and not target_negative:
            return "rebut"

    return None


def build_relations(payload: Dict[str, object]) -> Dict[str, object]:
    prop_map = proposition_map(payload)
    arguments = payload.get("arguments", [])
    if not isinstance(arguments, list):
        raise ValueError("Input JSON must contain an 'arguments' list")

    relations: List[Dict[str, str]] = []
    next_relation_id = 1

    for source in arguments:
        for target in arguments:
            if source["id"] == target["id"]:
                continue
            relation_type = classify_relation(source, target, prop_map)
            if relation_type is None:
                continue
            relations.append(
                {
                    "id": f"r{next_relation_id}",
                    "source": source["id"],
                    "target": target["id"],
                    "type": relation_type,
                }
            )
            next_relation_id += 1

    return {
        "propositions": payload.get("propositions", []),
        "arguments": arguments,
        "relations": relations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Layer 3 relation extractor prototype")
    parser.add_argument("--input-file", help="Path to Layer 2 JSON")
    parser.add_argument("--text", help="Raw input text is not yet supported directly")
    args = parser.parse_args()

    payload = load_payload(args)
    print(json.dumps(build_relations(payload), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
