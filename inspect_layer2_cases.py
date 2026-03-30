#!/usr/bin/env python3
"""
Print a readable view of Layer 2 examples or hard cases.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect Layer 2 case files")
    parser.add_argument("input_file", help="Path to a Layer 2 example JSON file")
    parser.add_argument("--case-id", help="Optional single case id to print")
    args = parser.parse_args()

    examples = json.loads(Path(args.input_file).read_text(encoding="utf-8"))
    if args.case_id:
        examples = [example for example in examples if example.get("id") == args.case_id]

    if not examples:
        raise ValueError("No matching cases found")

    for example in examples:
        print(f"Case: {example['id']}")
        print("Text:")
        print(example.get("text", ""))
        print("Propositions:")
        for proposition in example.get("propositions", []):
            print(f"  {proposition['id']}: {proposition['text']}")
        print("Gold arguments:")
        for argument in example.get("arguments", []):
            premises = ", ".join(argument.get("premises", []))
            print(f"  {argument['id']}: {argument['claim']} <- [{premises}]")
        print()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
