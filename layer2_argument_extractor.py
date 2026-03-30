#!/usr/bin/env python3
"""
Layer 2 prototype: build argument objects from proposition units.

This is a transparent heuristic baseline. It supports:
- raw text input via the Layer 1 extractor
- proposition JSON input
- subarguments, where a proposition can be both a claim and a premise

Usage:
  python3 layer2_argument_extractor.py --text "Students already work and pay taxes. Therefore, they should be allowed to vote."
  python3 layer2_argument_extractor.py --input-file /path/to/propositions.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from layer1_proposition_extractor import build_output as build_layer1_output


CONCLUSION_MARKERS = (
    "therefore",
    "thus",
    "so",
    "hence",
    "consequently",
    "as a result",
)

CLAIM_PATTERNS = (
    r"\bshould\b",
    r"\bmust\b",
    r"\bought to\b",
    r"\bneed(?:s)? to\b",
    r"\bhas to\b",
    r"\bit is (?:unfair|fair|wrong|right|necessary|important|harmful|useful)\b",
)

STRONG_NORMATIVE_PATTERNS = (
    r"\bshould\b",
    r"\bmust\b",
    r"\bought to\b",
    r"\bneed(?:s)? to\b",
    r"\bhas to\b",
)

PREMISE_MARKERS = (
    "because",
    "since",
    "given that",
    "for example",
    "for instance",
    "in addition",
    "additionally",
    "moreover",
    "furthermore",
)

COUNTER_MARKERS = (
    "although",
    "however",
    "but",
    "even though",
    "admittedly",
    "granted",
)

STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "but",
    "if",
    "to",
    "of",
    "in",
    "on",
    "for",
    "with",
    "their",
    "they",
    "it",
    "this",
    "that",
    "these",
    "those",
    "our",
}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def normalized_start(text: str) -> str:
    lowered = text.strip().lower()
    return re.sub(r"^(and|or|but)\s+", "", lowered)


def strip_leading_marker(text: str, markers: Sequence[str]) -> str:
    stripped = text.strip()
    for marker in sorted(markers, key=len, reverse=True):
        pattern = rf"^(?:{re.escape(marker)})[,\s]+(.+)$"
        match = re.match(pattern, stripped, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return stripped


def is_likely_claim(text: str) -> bool:
    lowered = normalized_start(text)
    if any(lowered.startswith(marker) for marker in CONCLUSION_MARKERS):
        return True
    if any(lowered.startswith(marker) for marker in COUNTER_MARKERS):
        return True
    return any(re.search(pattern, lowered) for pattern in CLAIM_PATTERNS)


def is_likely_premise(text: str) -> bool:
    lowered = normalized_start(text)
    return any(lowered.startswith(marker) for marker in PREMISE_MARKERS)


def is_counter_marked(text: str) -> bool:
    lowered = normalized_start(text)
    return any(lowered.startswith(marker) for marker in COUNTER_MARKERS)


def proposition_score(text: str) -> Dict[str, int]:
    claim_score = 0
    premise_score = 0
    lowered = normalized_start(text)

    if any(lowered.startswith(marker) for marker in CONCLUSION_MARKERS):
        claim_score += 3
    if any(lowered.startswith(marker) for marker in COUNTER_MARKERS):
        claim_score += 2
    if any(re.search(pattern, lowered) for pattern in CLAIM_PATTERNS):
        claim_score += 2
    if any(re.search(pattern, lowered) for pattern in STRONG_NORMATIVE_PATTERNS):
        claim_score += 2
    if is_likely_premise(text):
        premise_score += 2
    if re.search(r"\b(is|are|was|were)\b", lowered):
        premise_score += 1
    if re.search(r"\b(will|would|can|could)\b", lowered):
        claim_score += 1

    return {"claim": claim_score, "premise": premise_score}


def content_tokens(text: str) -> List[str]:
    return [token for token in re.findall(r"\b\w+\b", text.lower()) if token not in STOPWORDS]


def shared_content_count(left: str, right: str) -> int:
    return len(set(content_tokens(left)) & set(content_tokens(right)))


def starts_with_pronoun(text: str) -> bool:
    return bool(re.match(r"^(it|they|this|that|these|those)\b", text.strip(), flags=re.IGNORECASE))


def is_counter_continuation(index: int, propositions: Sequence[Dict[str, str]]) -> bool:
    if index <= 0:
        return False
    text = propositions[index]["text"].strip().lower()
    previous_text = propositions[index - 1]["text"]
    return text.startswith("and ") and is_counter_marked(previous_text)


def load_propositions_from_json(path: Path) -> Dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    propositions = payload.get("propositions")
    if not isinstance(propositions, list):
        raise ValueError("Input JSON must contain a 'propositions' list")
    return payload


def build_input_payload(args: argparse.Namespace) -> Dict[str, object]:
    if args.input_file:
        return load_propositions_from_json(Path(args.input_file))
    if args.text:
        return build_layer1_output(args.text, mode=args.mode, style=args.style)
    raise ValueError("Provide either --text or --input-file")


def select_primary_claim(propositions: Sequence[Dict[str, str]]) -> int | None:
    if not propositions:
        return None

    scored = []
    for index, proposition in enumerate(propositions):
        scores = proposition_score(proposition["text"])
        tie_break = index / max(len(propositions), 1)
        scored.append((scores["claim"] - scores["premise"], scores["claim"], tie_break, index))

    best = max(scored)
    best_index = best[-1]
    if best[0] <= 0 and best[1] == 0:
        return len(propositions) - 1
    return best_index


def is_strong_normative_claim(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in STRONG_NORMATIVE_PATTERNS)


def build_chain_arguments(propositions: Sequence[Dict[str, str]]) -> List[Dict[str, object]]:
    if not propositions:
        return []

    arguments: List[Dict[str, object]] = []
    next_argument_id = 1
    scores = [proposition_score(proposition["text"]) for proposition in propositions]
    candidate_claim_indices = [index for index, proposition in enumerate(propositions) if is_likely_claim(proposition["text"])]

    # Two predictive statements with no explicit conclusion marker are often
    # better treated as competing standalone claims than forced into support.
    if len(propositions) == 2 and not candidate_claim_indices:
        if all(scores[index]["claim"] >= 1 for index in range(2)):
            return [
                {"id": "a1", "claim": propositions[0]["id"], "premises": []},
                {"id": "a2", "claim": propositions[1]["id"], "premises": []},
            ]

    # Common pattern: factual support -> intermediate conclusion -> final normative claim.
    if len(propositions) >= 3:
        first_index = 0
        final_index = len(propositions) - 1
        first_text = propositions[first_index]["text"]
        final_text = propositions[final_index]["text"]
        final_is_strong_claim = proposition_score(final_text)["claim"] >= 2 or is_likely_claim(final_text)
        first_is_strong_claim = proposition_score(first_text)["claim"] >= 2 or is_likely_claim(first_text)
        penultimate_index = final_index - 1
        penultimate_text = propositions[penultimate_index]["text"]
        penultimate_score = proposition_score(penultimate_text)
        penultimate_is_intermediate = (
            not is_likely_premise(penultimate_text)
            and (
                penultimate_score["claim"] >= 1
                or (
                    shared_content_count(penultimate_text, final_text) >= 1
                    and not starts_with_pronoun(penultimate_text)
                )
            )
        )

        if final_is_strong_claim and penultimate_is_intermediate:
            first_argument_premises = [proposition["id"] for proposition in propositions[:penultimate_index]]
            if first_argument_premises:
                arguments.append(
                    {
                        "id": f"a{next_argument_id}",
                        "claim": propositions[penultimate_index]["id"],
                        "premises": first_argument_premises,
                    }
                )
                next_argument_id += 1
                arguments.append(
                    {
                        "id": f"a{next_argument_id}",
                        "claim": propositions[final_index]["id"],
                        "premises": [propositions[penultimate_index]["id"]],
                    }
                )
                next_argument_id += 1

                for index, proposition in enumerate(propositions[:penultimate_index]):
                    lowered = proposition["text"].lower()
                    if any(lowered.startswith(marker) for marker in COUNTER_MARKERS):
                        arguments.append(
                            {
                                "id": f"a{next_argument_id}",
                                "claim": proposition["id"],
                                "premises": [],
                            }
                        )
                        next_argument_id += 1

                return deduplicate_arguments(arguments)

        # Claim introduced first, then elaborated by factual statements after a colon.
        if first_text.strip().endswith(":"):
            colon_premises = []
            counter_claims = []
            for index in range(1, len(propositions)):
                proposition = propositions[index]
                text = proposition["text"]
                if is_counter_marked(text):
                    counter_claims.append(proposition["id"])
                    continue
                if counter_claims:
                    # After a counter move starts, remaining material is beyond Layer 2
                    # unless it is explicit marked support.
                    if is_likely_premise(text):
                        continue
                    continue
                if proposition_score(text)["premise"] >= proposition_score(text)["claim"] or text.strip().lower().startswith("and "):
                    colon_premises.append(proposition["id"])
            if colon_premises:
                arguments.append(
                    {
                        "id": f"a{next_argument_id}",
                        "claim": propositions[first_index]["id"],
                        "premises": colon_premises,
                    }
                )
                next_argument_id += 1
                for counter_id in counter_claims:
                    arguments.append(
                        {
                            "id": f"a{next_argument_id}",
                            "claim": counter_id,
                            "premises": [],
                        }
                    )
                    next_argument_id += 1
                return deduplicate_arguments(arguments)

        # Common corpus pattern: explicit normative claim first, then reasons later.
        # Example: "We should X. Because Y. Also Z."
        if first_is_strong_claim and is_strong_normative_claim(first_text):
            later_premises = [
                proposition["id"]
                for index, proposition in enumerate(propositions[1:], start=1)
                if not is_counter_marked(proposition["text"])
                and not is_counter_continuation(index, propositions)
                and (
                    is_likely_premise(proposition["text"])
                    or proposition_score(proposition["text"])["premise"] >= proposition_score(proposition["text"])["claim"]
                )
            ]
            if later_premises:
                arguments.append(
                    {
                        "id": f"a{next_argument_id}",
                        "claim": propositions[first_index]["id"],
                        "premises": later_premises,
                    }
                )
                next_argument_id += 1

                for index, proposition in enumerate(propositions[1:], start=1):
                    if is_counter_marked(proposition["text"]) or is_counter_continuation(index, propositions):
                        arguments.append(
                            {
                                "id": f"a{next_argument_id}",
                                "claim": proposition["id"],
                                "premises": [],
                            }
                        )
                        next_argument_id += 1

                for index, proposition in enumerate(propositions):
                    if index == 0:
                        continue
                    if (is_counter_marked(proposition["text"]) or is_counter_continuation(index, propositions)) and proposition["id"] not in {argument["claim"] for argument in arguments}:
                        arguments.append(
                            {
                                "id": f"a{next_argument_id}",
                                "claim": proposition["id"],
                                "premises": [],
                            }
                        )
                        next_argument_id += 1

                return deduplicate_arguments(arguments)

    # If we only see one explicit claim candidate, keep the old direct-support behavior.
    if len(candidate_claim_indices) <= 1:
        claim_index = select_primary_claim(propositions)
        if claim_index is None:
            return []
        if claim_index == 0 and is_strong_normative_claim(propositions[claim_index]["text"]):
            direct_premises = []
        else:
            direct_premises = [
                proposition["id"]
                for index, proposition in enumerate(propositions[:claim_index])
                if not is_counter_marked(proposition["text"]) and not is_counter_continuation(index, propositions)
            ]
        following_premises = [
            proposition["id"]
            for proposition in propositions[claim_index + 1 :]
            if is_likely_premise(proposition["text"])
        ]
        arguments.append(
            {
                "id": f"a{next_argument_id}",
                "claim": propositions[claim_index]["id"],
                "premises": direct_premises + following_premises,
            }
        )
        next_argument_id += 1

        for index, proposition in enumerate(propositions[:claim_index]):
            if is_counter_marked(proposition["text"]) or is_counter_continuation(index, propositions):
                arguments.append(
                    {
                        "id": f"a{next_argument_id}",
                        "claim": proposition["id"],
                        "premises": [],
                    }
                )
                next_argument_id += 1

        return deduplicate_arguments(arguments)

    used_as_claim = set()

    # Build arguments for earlier claim-like propositions that have supporting context before them.
    for claim_index in candidate_claim_indices[:-1]:
        previous_props = propositions[:claim_index]
        if not previous_props:
            continue
        previous_nonclaim = [
            proposition["id"]
            for offset, proposition in enumerate(previous_props)
            if scores[offset]["claim"] <= scores[offset]["premise"]
        ]
        premises = previous_nonclaim[-1:] if previous_nonclaim else [previous_props[-1]["id"]]
        arguments.append(
            {
                "id": f"a{next_argument_id}",
                "claim": propositions[claim_index]["id"],
                "premises": premises,
            }
        )
        used_as_claim.add(claim_index)
        next_argument_id += 1

    # Build the final/main claim using the nearest earlier claim if one exists.
    final_claim_index = candidate_claim_indices[-1]
    final_premises: List[str] = []
    earlier_claims = [index for index in candidate_claim_indices[:-1] if index in used_as_claim]
    if earlier_claims:
        final_premises.append(propositions[earlier_claims[-1]]["id"])
    else:
        final_premises.extend(
            proposition["id"]
            for index, proposition in enumerate(propositions[:final_claim_index])
            if not is_counter_marked(proposition["text"]) and not is_counter_continuation(index, propositions)
        )

    # Also keep nearby factual support that appears directly before the final claim.
    trailing_support = []
    for index in range(max(0, final_claim_index - 2), final_claim_index):
        if (
            index not in used_as_claim
            and scores[index]["claim"] <= scores[index]["premise"]
            and not is_counter_marked(propositions[index]["text"])
            and not is_counter_continuation(index, propositions)
        ):
            trailing_support.append(propositions[index]["id"])
    for premise_id in trailing_support:
        if premise_id not in final_premises:
            final_premises.append(premise_id)

    following_support = [
        proposition["id"]
        for proposition in propositions[final_claim_index + 1 :]
        if is_likely_premise(proposition["text"])
    ]
    for premise_id in following_support:
        if premise_id not in final_premises:
            final_premises.append(premise_id)

    arguments.append(
        {
            "id": f"a{next_argument_id}",
            "claim": propositions[final_claim_index]["id"],
            "premises": final_premises,
        }
    )
    used_as_claim.add(final_claim_index)
    next_argument_id += 1

    # Counter-marked propositions that were not used become standalone claims.
    for index, proposition in enumerate(propositions):
        lowered = proposition["text"].lower()
        if index in used_as_claim:
            continue
        if any(normalized_start(lowered).startswith(marker) for marker in COUNTER_MARKERS) or is_counter_continuation(index, propositions):
            arguments.append(
                {
                    "id": f"a{next_argument_id}",
                    "claim": proposition["id"],
                    "premises": [],
                }
            )
            next_argument_id += 1

    return deduplicate_arguments(arguments)


def build_pairwise_arguments(propositions: Sequence[Dict[str, str]]) -> List[Dict[str, object]]:
    arguments: List[Dict[str, object]] = []
    next_argument_id = 1

    for index, proposition in enumerate(propositions):
        if not is_likely_claim(proposition["text"]):
            continue
        premises = []
        if index > 0:
            premises.append(propositions[index - 1]["id"])
        arguments.append(
            {
                "id": f"a{next_argument_id}",
                "claim": proposition["id"],
                "premises": premises,
            }
        )
        next_argument_id += 1

    if not arguments and propositions:
        arguments.append(
            {
                "id": "a1",
                "claim": propositions[-1]["id"],
                "premises": [p["id"] for p in propositions[:-1]],
            }
        )

    return deduplicate_arguments(arguments)


def deduplicate_arguments(arguments: Sequence[Dict[str, object]]) -> List[Dict[str, object]]:
    seen = set()
    deduped = []
    for argument in arguments:
        key = (argument["claim"], tuple(argument["premises"]))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(argument)
    return deduped


def annotate_roles(propositions: Sequence[Dict[str, str]], arguments: Sequence[Dict[str, object]]) -> List[Dict[str, object]]:
    claim_ids = {argument["claim"] for argument in arguments}
    premise_ids = {premise_id for argument in arguments for premise_id in argument["premises"]}

    annotated = []
    for proposition in propositions:
        roles = []
        if proposition["id"] in claim_ids:
            roles.append("claim")
        if proposition["id"] in premise_ids:
            roles.append("premise")
        if not roles:
            roles.append("unused")
        annotated.append(
            {
                "id": proposition["id"],
                "text": proposition["text"],
                "roles": roles,
            }
        )
    return annotated


def build_output(payload: Dict[str, object], strategy: str) -> Dict[str, object]:
    propositions = payload.get("propositions", [])
    if not isinstance(propositions, list):
        raise ValueError("Missing proposition list")

    normalized_props = [
        {
            "id": proposition["id"],
            "text": normalize_text(strip_leading_marker(proposition["text"], CONCLUSION_MARKERS)),
        }
        for proposition in propositions
    ]

    if strategy == "pairwise":
        arguments = build_pairwise_arguments(normalized_props)
    else:
        arguments = build_chain_arguments(normalized_props)

    return {
        "text": payload.get("text", ""),
        "propositions": annotate_roles(normalized_props, arguments),
        "arguments": arguments,
        "strategy": strategy,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Layer 2 argument extractor prototype")
    parser.add_argument("--text", help="Input paragraph")
    parser.add_argument("--input-file", help="Path to JSON containing propositions")
    parser.add_argument(
        "--strategy",
        choices=["chain", "pairwise"],
        default="chain",
        help="chain = prefer subarguments; pairwise = attach claims to previous proposition",
    )
    parser.add_argument(
        "--mode",
        choices=["preserve", "normalize"],
        default="preserve",
        help="Layer 1 mode used when --text is provided",
    )
    parser.add_argument(
        "--style",
        choices=["baseline", "corpus"],
        default="baseline",
        help="Layer 1 style used when --text is provided",
    )
    args = parser.parse_args()

    payload = build_input_payload(args)
    print(json.dumps(build_output(payload, strategy=args.strategy), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
