#!/usr/bin/env python3
"""
OpenAI-backed correction pass for suspicious Layer 3 support edges.

This script targets heuristic support relations that do not come from a direct
claim-as-premise reuse pattern and asks the model to choose the best relation:
- keep support in the same direction
- flip support direction
- relabel to rebut/undercut in either direction
- remove the relation
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from openai import OpenAI


MODEL = "gpt-5.4"

CORRECTION_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "action": {
                        "type": "string",
                        "enum": [
                            "keep",
                            "reverse_support",
                            "source_rebut_target",
                            "target_rebut_source",
                            "source_undercut_target",
                            "target_undercut_source",
                            "drop",
                        ],
                    },
                },
                "required": ["id", "action"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["decisions"],
    "additionalProperties": False,
}


SYSTEM_PROMPT = """You correct suspicious support relations between arguments.

You will receive:
- propositions
- arguments
- a set of suspicious support relations proposed by a heuristic

For each suspicious relation choose one action:
- keep: keep source -> target as support
- reverse_support: replace with target -> source as support
- source_rebut_target: replace with source -> target as rebut
- target_rebut_source: replace with target -> source as rebut
- source_undercut_target: replace with source -> target as undercut
- target_undercut_source: replace with target -> source as undercut
- drop: remove the relation

Rules:
1. Use only the provided text and arguments.
2. Prefer rebut when one argument gives a reason against the other's conclusion or recommendation.
3. Prefer undercut when one argument attacks the quality, relevance, or sufficiency of the other's support.
4. Prefer support when one argument strengthens the other's conclusion.
5. Use reverse_support only when the heuristic direction is clearly backward.
6. Use drop only when no clear relation holds.
7. Return only valid JSON matching the schema.
"""


def load_payload(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def is_direct_support(relation: dict, arguments_by_id: dict) -> bool:
    if relation.get("type") != "support":
        return False
    source = arguments_by_id.get(relation["source"])
    target = arguments_by_id.get(relation["target"])
    if source is None or target is None:
        return False
    return source["claim"] in target.get("premises", [])


def build_user_prompt(payload: dict, suspicious_relations: list[dict]) -> str:
    compact = {
        "propositions": payload.get("propositions", []),
        "arguments": payload.get("arguments", []),
        "suspicious_relations": suspicious_relations,
    }
    return (
        "Correct the following suspicious support relations.\n\n"
        "Input:\n"
        f"{json.dumps(compact, ensure_ascii=True, indent=2)}"
    )


def extract_json_text(response) -> str:
    if hasattr(response, "output_text") and response.output_text:
        return response.output_text
    try:
        return response.output[0].content[0].text
    except Exception as exc:  # pragma: no cover
        raise ValueError(f"Could not read model output: {exc}") from exc


def apply_decisions(payload: dict, decisions: list[dict]) -> dict:
    relations = payload.get("relations", [])
    relation_by_id = {relation["id"]: relation for relation in relations}
    decision_by_id = {decision["id"]: decision["action"] for decision in decisions}

    corrected = []
    for relation in relations:
        action = decision_by_id.get(relation["id"])
        if not action:
            corrected.append(relation)
            continue

        source = relation["source"]
        target = relation["target"]

        if action == "keep":
            corrected.append(relation)
        elif action == "reverse_support":
            corrected.append({"id": relation["id"], "source": target, "target": source, "type": "support"})
        elif action == "source_rebut_target":
            corrected.append({"id": relation["id"], "source": source, "target": target, "type": "rebut"})
        elif action == "target_rebut_source":
            corrected.append({"id": relation["id"], "source": target, "target": source, "type": "rebut"})
        elif action == "source_undercut_target":
            corrected.append({"id": relation["id"], "source": source, "target": target, "type": "undercut"})
        elif action == "target_undercut_source":
            corrected.append({"id": relation["id"], "source": target, "target": source, "type": "undercut"})
        elif action == "drop":
            continue

    return {
        "propositions": payload.get("propositions", []),
        "arguments": payload.get("arguments", []),
        "relations": corrected,
        "correction_decisions": decisions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Correct suspicious support relations with OpenAI")
    parser.add_argument("--input-file", required=True, help="Path to Layer 3 heuristic output JSON")
    parser.add_argument("--model", default=MODEL, help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    payload = load_payload(args.input_file)
    arguments = payload.get("arguments", [])
    arguments_by_id = {argument["id"]: argument for argument in arguments}
    suspicious_relations = [
        relation
        for relation in payload.get("relations", [])
        if relation.get("type") == "support" and not is_direct_support(relation, arguments_by_id)
    ]

    if not suspicious_relations:
        print(json.dumps(payload, ensure_ascii=True, indent=2))
        return

    client = OpenAI()
    response = client.responses.create(
        model=args.model,
        reasoning={"effort": args.reasoning_effort},
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(payload, suspicious_relations)},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "layer3_support_correction",
                "schema": CORRECTION_SCHEMA,
                "strict": True,
            }
        },
    )

    parsed = json.loads(extract_json_text(response))
    decisions = parsed.get("decisions", [])
    corrected = apply_decisions(payload, decisions)
    print(json.dumps(corrected, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
