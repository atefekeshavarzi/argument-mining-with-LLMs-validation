#!/usr/bin/env python3
"""
Run the Layer 2 evaluation suite and save a consolidated report.

This is a convenience script for checkpointing Layer 2 before moving to Layer 3.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run_json_command(command: list[str]) -> dict:
    output = subprocess.check_output(command, text=True)
    return json.loads(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Layer 2 evaluation report")
    parser.add_argument(
        "--corpus-dir",
        required=True,
        help="Path to arg-microtexts corpus/en",
    )
    parser.add_argument(
        "--output-file",
        default="/Users/atefeh/Documents/Playground/layer2_evaluation_report.json",
        help="Where to write the report JSON",
    )
    args = parser.parse_args()

    playground = "/Users/atefeh/Documents/Playground"

    report = {
        "small_benchmark": run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer2.py",
            ]
        ),
        "xml_benchmark_with_rebuttals": run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer2_from_xml.py",
                "--corpus-dir",
                args.corpus_dir,
                "--include-rebuttals",
            ]
        ),
        "xml_benchmark_without_rebuttals": run_json_command(
            [
                "python3",
                f"{playground}/evaluate_layer2_from_xml.py",
                "--corpus-dir",
                args.corpus_dir,
            ]
        ),
        "hard_cases": {
            "micro_d08": run_json_command(
                [
                    "python3",
                    f"{playground}/evaluate_layer2_from_xml.py",
                    "--corpus-dir",
                    args.corpus_dir,
                    "--sample",
                    "micro_d08",
                    "--include-rebuttals",
                ]
            ),
            "micro_d10": run_json_command(
                [
                    "python3",
                    f"{playground}/evaluate_layer2_from_xml.py",
                    "--corpus-dir",
                    args.corpus_dir,
                    "--sample",
                    "micro_d10",
                    "--include-rebuttals",
                ]
            ),
        },
    }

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
