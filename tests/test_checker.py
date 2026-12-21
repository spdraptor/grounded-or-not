import json
import subprocess
import sys
import unittest

from examples.cases import EXAMPLE_CASES, SUPPORT_POLICY
from grounded_checker import Verdict, check_groundedness


class TestGroundedChecker(unittest.TestCase):
    def test_all_example_cases_match_expected_overall_verdict(self):
        for case in EXAMPLE_CASES:
            with self.subTest(case=case["name"]):
                report = check_groundedness(
                    reference=case["reference"],
                    answer=case["answer"],
                    required_facts=case.get("required_facts"),
                )
                self.assertEqual(report.overall_verdict.value, case["expected"])

    def test_partial_case_splits_supported_and_ungrounded_claims_and_flags_omissions(self):
        case = EXAMPLE_CASES[2]
        report = check_groundedness(
            reference=case["reference"],
            answer=case["answer"],
            required_facts=case["required_facts"],
        )
        self.assertEqual(report.overall_verdict, Verdict.PARTIAL)
        self.assertEqual(len(report.claims), 2)
        self.assertEqual(report.claims[0].verdict, Verdict.SUPPORTED)
        self.assertIn(report.claims[1].verdict, (Verdict.UNSUPPORTED, Verdict.PARTIAL))
        self.assertIn("original receipt", report.missing_required_facts)
        self.assertIn("original packaging", report.missing_required_facts)

    def test_numeric_contradiction_on_return_window(self):
        report = check_groundedness(
            reference=SUPPORT_POLICY,
            answer="Customers may return unopened items within 60 days of delivery for a full refund.",
        )
        self.assertEqual(report.overall_verdict, Verdict.CONTRADICTED)
        self.assertEqual(report.claims[0].verdict, Verdict.CONTRADICTED)
        self.assertIn("60", report.claims[0].reason)

    def test_negation_flip_is_caught_as_contradiction(self):
        report = check_groundedness(
            reference=SUPPORT_POLICY,
            answer="Digital gift cards are refundable and can be exchanged for cash.",
        )
        self.assertEqual(report.overall_verdict, Verdict.CONTRADICTED)

    def test_cli_demo_json_runs_cleanly(self):
        proc = subprocess.run(
            [sys.executable, "-m", "grounded_checker", "--demo", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        parsed = json.loads(proc.stdout)
        self.assertEqual(len(parsed), len(EXAMPLE_CASES))
        for item in parsed:
            self.assertEqual(item["overall_verdict"], item["expected"])


if __name__ == "__main__":
    unittest.main()
