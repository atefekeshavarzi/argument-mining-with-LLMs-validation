#!/usr/bin/env python3
"""
Build a small corpus-based Layer 2 hard-case dev set from Arg-Microtexts XML.

The selected cases are representative mismatch patterns for the current Layer 2
extractor:
- early claim with later support
- support plus `add`
- explicit rebuttal units
- support chains
- mixed pro/opp local structures
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from evaluate_layer2_from_xml import build_example_from_xml


DEFAULT_CASES = [
    "micro_d08",
    "micro_d10",
    "micro_b001",
    "micro_b005",
    "micro_b018",
    "micro_b023",
    "micro_b028",
    "micro_b036",
    "micro_k011",
    "micro_k020",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Layer 2 hard cases from XML")
    parser.add_argument("--corpus-dir", required=True, help="Path to corpus/en")
    parser.add_argument(
        "--output-file",
        default="/Users/atefeh/Documents/Playground/layer2_hard_cases.json",
        help="Where to write the hard-case JSON",
    )
    parser.add_argument(
        "--include-rebuttals",
        action="store_true",
        help="Include rebuttal-source ADUs as standalone arguments",
    )
    parser.add_argument(
        "--cases",
        nargs="*",
        default=DEFAULT_CASES,
        help="Specific XML document ids to include",
    )
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    examples: List[dict] = []

    for case_id in args.cases:
        xml_path = corpus_dir / f"{case_id}.xml"
        if not xml_path.exists():
            raise FileNotFoundError(f"Missing XML file for {case_id}")
        examples.append(build_example_from_xml(xml_path, include_rebuttals=args.include_rebuttals))

    output_path = Path(args.output_file)
    output_path.write_text(json.dumps(examples, ensure_ascii=True, indent=2), encoding="utf-8")
    print(f"Wrote {len(examples)} hard cases to {output_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
