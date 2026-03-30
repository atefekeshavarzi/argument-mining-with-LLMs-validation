#!/usr/bin/env python3
"""
OpenAI-backed Layer 3 relation validator.

This script takes the current heuristic Layer 3 output and asks the model to
check or relabel each predicted relation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from openai import OpenAI


MODEL = "gpt-5.4"

VALIDATION_SCHEMA = {
    "type": "object",
    "properties": {
        "validated_relations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "source": {"type": "string"},
                    "target": {"type": "string"},
                    "label": {
                        "type": "string",
                        "enum": ["support", "rebut", "undercut", "none"],
                    },
                },
                "required": ["id", "source", "target", "label"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["validated_relations"],
    "additionalProperties": False,
}


SYSTEM_PROMPT = """You validate relation labels between arguments.

Possible labels:
- support
- rebut
- undercut
- none

Definitions:
- support: the source argument strengthens or provides a reason for the target argument
- rebut: the source argument gives a reason against the target argument's conclusion, recommendation, decision, or standpoint
- undercut: the source argument attacks the relevance, sufficiency, or reliability of the target argument's support
- none: there is no clear relation

Rules:
1. Use only the provided propositions, arguments, and candidate relations.
2. For each candidate relation, return exactly one label.
3. If the predicted label is wrong, replace it with the best label.
4. Use `none` only when the candidate relation is clearly unsupported by the text.
5. Be conservative about deleting relations:
   - if a relation was proposed by the heuristic, prefer keeping or relabeling it unless there is strong evidence that no relation holds
   - if you are unsure between the predicted label and `none`, prefer the predicted label
   - if you are unsure between two non-none labels, choose the better non-none label
6. Rebut does not require exact logical negation.
7. A practical objection, harmful consequence, counter-consideration, or reason against adopting the target conclusion usually counts as rebut.
8. Standalone counter-considerations often rebut a main argument rather than having no relation.
9. When an argument's claim is reused as a reason for another argument, that is usually support, not none.
10. Sentiment can be a weak clue:
   - if the source presents a clearly negative evaluation of what the target recommends or defends, that often indicates rebut
   - but sentiment alone is not sufficient; the relation must still be argumentatively relevant
11. Do not invent new relations in this step.
12. Return only valid JSON matching the schema.
"""


def load_payload(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_user_prompt(payload: dict) -> str:
    compact = {
        "propositions": payload.get("propositions", []),
        "arguments": payload.get("arguments", []),
        "candidate_relations": payload.get("relations", []),
    }
    return (
        "Validate or relabel each candidate relation.\n\n"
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


def main() -> None:
    parser = argparse.ArgumentParser(description="OpenAI-backed Layer 3 validator")
    parser.add_argument("--input-file", required=True, help="Path to Layer 3 heuristic output JSON")
    parser.add_argument("--model", default=MODEL, help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    parser.add_argument(
        "--allow-delete",
        action="store_true",
        help="If set, relations relabeled as none are removed; otherwise the original heuristic label is kept",
    )
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError("OPENAI_API_KEY is not set")

    payload = load_payload(args.input_file)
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
                "name": "layer3_relation_validation",
                "schema": VALIDATION_SCHEMA,
                "strict": True,
            }
        },
    )

    parsed = json.loads(extract_json_text(response))
    validated = parsed.get("validated_relations", [])
    original_by_id = {relation["id"]: relation for relation in payload.get("relations", [])}

    final_relations = []
    for relation in validated:
        if relation["label"] == "none":
            if args.allow_delete:
                continue
            original = original_by_id.get(relation["id"])
            if original is None:
                continue
            final_relations.append(original)
            continue
        final_relations.append(
            {
                "id": relation["id"],
                "source": relation["source"],
                "target": relation["target"],
                "type": relation["label"],
            }
        )

    output = {
        "propositions": payload.get("propositions", []),
        "arguments": payload.get("arguments", []),
        "relations": final_relations,
        "validation": validated,
        "allow_delete": args.allow_delete,
    }
    print(json.dumps(output, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
