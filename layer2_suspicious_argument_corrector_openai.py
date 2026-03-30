#!/usr/bin/env python3
"""
OpenAI-backed correction pass for suspicious Layer 2 arguments.

This script targets heuristic arguments that look structurally risky, such as:
- very large premise lists
- arguments containing counter-marked premises
- likely chain/collapse patterns
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
                        "enum": ["keep", "replace"],
                    },
                    "replacement_arguments": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "claim": {"type": "string"},
                                "premises": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                            "required": ["id", "claim", "premises"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["id", "action", "replacement_arguments"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["decisions"],
    "additionalProperties": False,
}


SYSTEM_PROMPT = """You correct suspicious argument objects.

You will receive:
- propositions
- all current arguments
- a subset of suspicious arguments to review

For each suspicious argument, decide:
- keep: the argument is already good
- replace: replace it with one or more better argument objects

Rules:
1. Use only the given propositions.
2. Preserve proposition ids exactly.
3. A proposition may be a claim in one argument and a premise in another.
4. Prefer explicit arguments only.
5. If the heuristic collapsed a chain, split it into multiple arguments.
6. If the heuristic mixed counter-considerations into support, remove them from the support argument.
7. If an argument is correct, choose keep.
8. Return only valid JSON matching the schema.
"""


COUNTER_MARKERS = ("although", "however", "but", "yet", "despite", "granted")


def load_payload(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalized_start(text: str) -> str:
    lowered = text.strip().lower()
    return re.sub(r"^(and|or|but)\s+", "", lowered)


def is_counter_marked(text: str) -> bool:
    lowered = normalized_start(text)
    return any(lowered.startswith(marker) for marker in COUNTER_MARKERS)


def find_suspicious_arguments(payload: dict) -> list[dict]:
    propositions = {proposition["id"]: proposition["text"] for proposition in payload.get("propositions", [])}
    suspicious = []
    for argument in payload.get("arguments", []):
        premises = argument.get("premises", [])
        premise_texts = [propositions.get(premise_id, "") for premise_id in premises]
        if len(premises) >= 3:
            suspicious.append(argument)
            continue
        if any(is_counter_marked(text) for text in premise_texts):
            suspicious.append(argument)
            continue
    return suspicious


def build_user_prompt(payload: dict, suspicious_arguments: list[dict]) -> str:
    compact = {
        "propositions": payload.get("propositions", []),
        "all_arguments": payload.get("arguments", []),
        "suspicious_arguments": suspicious_arguments,
    }
    return (
        "Review the suspicious arguments and decide whether to keep or replace them.\n\n"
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
    decision_by_id = {decision["id"]: decision for decision in decisions}
    final_arguments = []

    for argument in payload.get("arguments", []):
        decision = decision_by_id.get(argument["id"])
        if not decision or decision["action"] == "keep":
            final_arguments.append(argument)
            continue
        if decision["action"] == "replace":
            final_arguments.extend(decision.get("replacement_arguments", []))

    return {
        "text": payload.get("text", ""),
        "propositions": payload.get("propositions", []),
        "arguments": final_arguments,
        "correction_decisions": decisions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Correct suspicious Layer 2 arguments with OpenAI")
    parser.add_argument("--input-file", required=True, help="Path to Layer 2 heuristic output JSON")
    parser.add_argument("--model", default=MODEL, help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    payload = load_payload(args.input_file)
    suspicious_arguments = find_suspicious_arguments(payload)
    if not suspicious_arguments:
        print(json.dumps(payload, ensure_ascii=True, indent=2))
        return

    client = OpenAI()
    response = client.responses.create(
        model=args.model,
        reasoning={"effort": args.reasoning_effort},
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(payload, suspicious_arguments)},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "layer2_argument_correction",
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
