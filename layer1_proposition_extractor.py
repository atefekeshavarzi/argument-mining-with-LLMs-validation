#!/usr/bin/env python3
"""
Layer 1 prototype: split a short paragraph into proposition units.

Design goals:
- Keep the first version simple and rule-based.
- Preserve original wording as much as possible.
- Return proposition units in source order as JSON.

Usage:
  python3 layer1_proposition_extractor.py "The plan is expensive, and it will not work."
  python3 layer1_proposition_extractor.py --mode normalize "The plan is expensive, and it will not work."
"""

from __future__ import annotations

import argparse
import json
import re
from typing import List


FILLER_PREFIXES = [
    r"well,?\s+",
    r"you know,?\s+",
    r"i think\s+",
    r"in my opinion,?\s+",
]


INITIAL_SUBORDINATORS = (
    "although",
    "because",
    "if",
    "when",
    "while",
    "though",
    "even though",
    "even if",
    "since",
)

COORDINATING_CONNECTIVES = ("and", "but", "or", "yet")

BASELINE_SPLIT_PATTERNS = [
    re.compile(r"\s*,\s+and\s+", re.IGNORECASE),
    re.compile(r"\s*,\s+but\s+", re.IGNORECASE),
    re.compile(r"\s+but\s+", re.IGNORECASE),
]


def strip_fillers(text: str) -> str:
    cleaned = text.strip()
    for pattern in FILLER_PREFIXES:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def normalize_spacing(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)
    return text


def ensure_terminal_punctuation(text: str) -> str:
    if not text:
        return text
    if text[-1] in ".,!?:;":
        return text
    return text + "."


def split_initial_subordinator(sentence: str) -> List[str]:
    lowered = sentence.lower()
    if not lowered.startswith(INITIAL_SUBORDINATORS):
        return [sentence]

    match = re.match(r"^(?P<left>[^,]+,)\s+(?P<right>.+)$", sentence)
    if not match:
        return [sentence]
    return [match.group("left").strip(), match.group("right").strip()]


def split_after_colon(sentence: str) -> List[str]:
    match = re.match(r"^(?P<left>[^:]+:)\s+(?P<right>.+)$", sentence)
    if not match:
        return [sentence]

    right = match.group("right").strip()
    if not re.search(r"\b(is|are|was|were|will|would|can|could|should|has|have|had)\b", right, re.IGNORECASE):
        return [sentence]
    return [match.group("left").strip(), right]


def split_on_connective(sentence: str, connective: str) -> List[str]:
    comma_pattern = re.compile(rf"^(?P<left>.+?,)\s+(?P<right>{connective}\s+.+)$", re.IGNORECASE)
    comma_match = comma_pattern.match(sentence)
    if comma_match:
        return [comma_match.group("left").strip(), comma_match.group("right").strip()]

    plain_pattern = re.compile(rf"^(?P<left>.+?)\s+(?P<right>{connective}\s+.+)$", re.IGNORECASE)
    plain_match = plain_pattern.match(sentence)
    if plain_match and len(plain_match.group("left").split()) > 2:
        return [plain_match.group("left").strip(), plain_match.group("right").strip()]

    return [sentence]


def split_coordinated_clauses(sentence: str) -> List[str]:
    parts = [sentence]
    for connective in COORDINATING_CONNECTIVES:
        next_parts: List[str] = []
        for part in parts:
            split_parts = split_on_connective(part, connective)
            next_parts.extend(split_parts)
        parts = next_parts
    return parts


def split_sentence(sentence: str) -> List[str]:
    parts = [sentence]

    next_parts: List[str] = []
    for part in parts:
        next_parts.extend(split_after_colon(part))
    parts = next_parts

    next_parts = []
    for part in parts:
        next_parts.extend(split_initial_subordinator(part))
    parts = next_parts

    next_parts = []
    for part in parts:
        next_parts.extend(split_coordinated_clauses(part))
    parts = next_parts

    return [ensure_terminal_punctuation(normalize_spacing(p)) for p in parts if p]


def split_sentence_baseline(sentence: str) -> List[str]:
    parts = [sentence]
    for pattern in BASELINE_SPLIT_PATTERNS:
        next_parts: List[str] = []
        for part in parts:
            chunks = [chunk.strip() for chunk in pattern.split(part) if chunk.strip()]
            if len(chunks) > 1:
                next_parts.extend(chunks)
            else:
                next_parts.append(part.strip())
        parts = next_parts
    return [ensure_terminal_punctuation(normalize_spacing(p)) for p in parts if p]


def split_list_predicates(text: str) -> List[str]:
    """
    Handle patterns like:
    "The program is costly, ineffective, and unpopular."
    """
    match = re.match(
        r"^(?P<subject>.+?)\s+is\s+(?P<items>[^.?!]+?)(?P<end>[.?!]?)$",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return [text]

    items_part = match.group("items")
    if " and " not in items_part or "," not in items_part:
        return [text]

    normalized_items_part = re.sub(r",?\s+and\s+", ", ", items_part)
    raw_items = re.split(r",\s*", normalized_items_part)
    items = [item.strip() for item in raw_items if item.strip()]
    if len(items) < 3:
        return [text]

    subject = match.group("subject").strip()
    return [f"{subject} is {item}." for item in items]


def maybe_normalize_subject(parts: List[str]) -> List[str]:
    """
    Very small normalization pass for a common pattern:
    "The plan is expensive, and it will not work."
    -> "The plan is expensive." / "The plan will not work."

    This only fires when the second clause starts with 'it'.
    """
    if len(parts) != 2:
        return parts

    first, second = parts
    subject_match = re.match(r"^(?P<subject>(?:The|This|That|These|Those)\s+[^.?!,]+?)\s+(?:is|are|was|were)\b", first)
    second_match = re.match(r"^(?:it|It)\s+(.+)$", second)
    if not subject_match or not second_match:
        return parts

    rebuilt_subject = subject_match.group("subject")
    return [first, f"{rebuilt_subject} {second_match.group(1)}"]


def split_into_sentences(text: str) -> List[str]:
    chunks = re.split(r"(?<=[.!?])\s+", text.strip())
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def extract_propositions(text: str, mode: str = "preserve", style: str = "baseline") -> List[str]:
    propositions: List[str] = []
    cleaned_text = normalize_spacing(strip_fillers(text))

    for sentence in split_into_sentences(cleaned_text):
        list_split = split_list_predicates(sentence)
        for item in list_split:
            if style == "corpus":
                units = split_sentence(item)
            else:
                units = split_sentence_baseline(item)
            if mode == "normalize":
                units = [ensure_terminal_punctuation(normalize_spacing(u)) for u in maybe_normalize_subject(units)]
            propositions.extend(units)

    return propositions


def build_output(text: str, mode: str, style: str) -> dict:
    propositions = extract_propositions(text, mode=mode, style=style)
    return {
        "text": text,
        "mode": mode,
        "style": style,
        "propositions": [
            {"id": f"p{i}", "text": proposition}
            for i, proposition in enumerate(propositions, start=1)
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Layer 1 proposition extractor prototype")
    parser.add_argument("text", help="Input paragraph")
    parser.add_argument(
        "--mode",
        choices=["preserve", "normalize"],
        default="preserve",
        help="preserve = keep original wording as much as possible; normalize = small safe rewrites",
    )
    parser.add_argument(
        "--style",
        choices=["baseline", "corpus"],
        default="baseline",
        help="baseline = simpler segmentation; corpus = more EDU-oriented segmentation",
    )
    args = parser.parse_args()

    print(json.dumps(build_output(args.text, mode=args.mode, style=args.style), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
