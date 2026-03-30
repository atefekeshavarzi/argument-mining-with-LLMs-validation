#!/usr/bin/env python3
"""
Run the Layer 3 evaluation suite and save a consolidated report.

This checkpoints the current Layer 3 state before further changes.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def run_json_command(command: list[str]) -> dict:
    output = subprocess.check_output(command, text=True)
    return json.loads(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Layer 3 evaluation report")
    parser.add_argument(
        "--output-file",
        default="/Users/atefeh/Documents/Playground/layer3_evaluation_report.json",
        help="Where to write the report JSON",
    )
    parser.add_argument(
        "--include-openai",
        action="store_true",
        help="Also run OpenAI-based Layer 3 evaluations if OPENAI_API_KEY is set",
    )
    parser.add_argument("--model", default="gpt-5.4", help="OpenAI model name")
    parser.add_argument("--reasoning-effort", choices=["low", "medium", "high"], default="medium")
    args = parser.parse_args()

    playground = "/Users/atefeh/Documents/Playground"

    report = {
        "heuristic_baseline": run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer3.py",
            ]
        )
    }

    if args.include_openai and os.getenv("OPENAI_API_KEY"):
        report["openai_validator_no_delete"] = run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer3_openai_validation.py",
                "--model",
                args.model,
                "--reasoning-effort",
                args.reasoning_effort,
            ]
        )
        report["openai_validator_allow_delete"] = run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer3_openai_validation.py",
                "--model",
                args.model,
                "--reasoning-effort",
                args.reasoning_effort,
                "--allow-delete",
            ]
        )
        report["openai_suspicious_support_corrector"] = run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer3_support_corrector_openai.py",
                "--model",
                args.model,
                "--reasoning-effort",
                args.reasoning_effort,
            ]
        )
    elif args.include_openai:
        report["openai_status"] = {"skipped": True, "reason": "OPENAI_API_KEY is not set"}

    output_path = Path(args.output_file)
    output_path.write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    print(f"\nSaved report to {output_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
