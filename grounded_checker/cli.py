"""CLI entrypoint for the groundedness checker."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .checker import GroundReport, check_groundedness


def format_report(report: GroundReport, title: Optional[str] = None) -> str:
    lines: List[str] = []
    if title:
        lines.append(f"=== {title} ===")
    lines.append(f"Overall verdict: {report.overall_verdict.value.upper()}")
    for idx, item in enumerate(report.claims, start=1):
        lines.append(f"  {idx}. [{item.verdict.value.upper()}] {item.claim}")
        lines.append(f"     Reason: {item.reason}")
        if item.evidence:
            lines.append(f"     Evidence: {item.evidence}")
    if report.missing_required_facts:
        lines.append("  Missing required facts:")
        for fact in report.missing_required_facts:
            lines.append(f"    - {fact}")
    return "\n".join(lines)


def run_demo(as_json: bool = False) -> int:
    from examples.cases import EXAMPLE_CASES

    outputs = []
    for case in EXAMPLE_CASES:
        report = check_groundedness(
            reference=case["reference"],
            answer=case["answer"],
            required_facts=case.get("required_facts"),
        )
        if as_json:
            outputs.append({"name": case["name"], "expected": case["expected"], **report.to_dict()})
        else:
            print(format_report(report, title=f"{case['name']} (expected: {case['expected']})"))
            print()
    if as_json:
        print(json.dumps(outputs, indent=2))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="grounded_checker",
        description="Check whether an AI support answer is grounded in a reference policy document.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in example cases.")
    parser.add_argument("--reference", type=Path, help="Path to reference policy text file.")
    parser.add_argument("--answer", type=Path, help="Path to AI answer text file.")
    parser.add_argument("--ref-text", type=str, help="Inline reference policy text.")
    parser.add_argument("--ans-text", type=str, help="Inline AI answer text.")
    parser.add_argument(
        "--require",
        action="append",
        default=[],
        help="Required fact that must appear in the answer (repeatable).",
    )
    parser.add_argument("--json", action="store_true", help="Print output as JSON.")

    args = parser.parse_args(argv)

    if args.demo:
        return run_demo(as_json=args.json)

    ref_text = args.ref_text
    if args.reference:
        ref_text = args.reference.read_text(encoding="utf-8")

    ans_text = args.ans_text
    if args.answer:
        ans_text = args.answer.read_text(encoding="utf-8")

    if not ref_text or not ans_text:
        parser.error("Provide --demo, or both (--reference/--ref-text) and (--answer/--ans-text).")

    report = check_groundedness(ref_text, ans_text, required_facts=args.require)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
