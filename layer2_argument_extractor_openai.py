#!/usr/bin/env python3
"""
OpenAI-backed Layer 2 argument extractor.

This script sends proposition units to an OpenAI model and requests structured
JSON output that matches the Layer 2 argument schema.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from openai import OpenAI

from layer1_proposition_extractor import build_output as build_layer1_output


MODEL = "gpt-5.4"

ARGUMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "arguments": {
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
        }
    },
    "required": ["arguments"],
    "additionalProperties": False,
}


SYSTEM_PROMPT = """You extract explicit arguments from proposition units.

Rules:
1. Use only the given propositions.
2. Do not rewrite proposition text.
3. A proposition may be both a claim and a premise.
4. Extract explicit arguments only.
5. Do not invent implicit claims unless they are explicitly requested.
6. If two propositions express opposing viewpoints, represent them as separate arguments if both are explicit.
7. Do not classify attack or support relations between arguments yet.
8. Return only valid JSON matching the schema.

Definition:
An argument is a local structure with one claim and zero or more premises that support that claim.
"""


def load_payload(args: argparse.Namespace) -> dict:
    if args.input_file:
        return json.loads(Path(args.input_file).read_text(encoding="utf-8"))
    if args.text:
        return build_layer1_output(args.text, mode=args.mode, style=args.style)
    raise ValueError("Provide either --text or --input-file")


def build_user_prompt(payload: dict) -> str:
    return (
        "Extract explicit arguments from the following proposition list.\n\n"
        "Input:\n"
        f"{json.dumps({'propositions': payload['propositions']}, ensure_ascii=True, indent=2)}"
    )


def extract_json_text(response) -> str:
    if hasattr(response, "output_text") and response.output_text:
        return response.output_text
    try:
        return response.output[0].content[0].text
    except Exception as exc:  # pragma: no cover
        raise ValueError(f"Could not read model output: {exc}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenAI-backed Layer 2 extractor")
    parser.add_argument("--text", help="Input paragraph")
    parser.add_argument("--input-file", help="Path to JSON containing propositions")
    parser.add_argument("--model", default=MODEL, help="OpenAI model name")
    parser.add_argument("--mode", choices=["preserve", "normalize"], default="preserve")
    parser.add_argument("--style", choices=["baseline", "corpus"], default="baseline")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    payload = load_payload(args)
    client = OpenAI()
    response = client.responses.create(
        model=args.model,
        reasoning={"effort": args.reasoning_effort},
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(payload)},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "layer2_arguments",
                "schema": ARGUMENT_SCHEMA,
                "strict": True,
            }
        },
    )

    parsed = json.loads(extract_json_text(response))
    output = {
        "propositions": payload.get("propositions", []),
        "arguments": parsed.get("arguments", []),
    }
    print(json.dumps(output, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
