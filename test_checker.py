import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from checker import check


ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"
RETURN_RULE = "Unopened items can be returned within 30 days."
SHIPPING_RULE = "Outbound shipping is free on orders over $50."


class CheckerTests(unittest.TestCase):
    def test_check(self):
        policy = (EXAMPLES / "policy.txt").read_text(encoding="utf-8")
        supported, unsupported, mixed = (
            (EXAMPLES / f"{name}.txt").read_text(encoding="utf-8")
            for name in ("supported", "unsupported", "mixed")
        )
        matched_return = (RETURN_RULE, "supported", RETURN_RULE, 1)
        decimal_rule = "Standard delivery costs $12.50."
        wrapped_shipping = "  Outbound shipping is free\r\n    on orders over $50.  "
        cases = [
            ("verbatim", policy, supported, [matched_return]),
            (
                "changed deadline",
                policy,
                unsupported,
                [("Unopened items can be returned within 60 days.", "not_supported", None, None)],
            ),
            (
                "mixed",
                policy,
                mixed,
                [matched_return, ("Return shipping is free.", "not_supported", None, None)],
            ),
            (
                "neighboring exception",
                RETURN_RULE + " Final-sale items are excluded.",
                RETURN_RULE,
                [(RETURN_RULE, "not_supported", None, None)],
            ),
            (
                "decimal bullet",
                decimal_rule,
                f"- {decimal_rule}",
                [(decimal_rule, "supported", decimal_rule, 1)],
            ),
            (
                "bullets and blank lines without punctuation",
                policy,
                f"1. {RETURN_RULE[:-1]}\n* {SHIPPING_RULE[:-1]}\n\nReturn shipping is free",
                [
                    (RETURN_RULE[:-1], "supported", RETURN_RULE, 1),
                    (SHIPPING_RULE[:-1], "supported", SHIPPING_RULE, 3),
                    ("Return shipping is free", "not_supported", None, None),
                ],
            ),
            (
                "original whitespace and first eligible match",
                f"{RETURN_RULE}\r\n\r\n{wrapped_shipping}\r\n\r\n{SHIPPING_RULE}",
                SHIPPING_RULE,
                [(SHIPPING_RULE, "supported", wrapped_shipping, 3)],
            ),
        ]
        for claim in (
            "Items can be returned within 30 days.",
            "You have 30 days to return an item if it’s still sealed.",
            "unopened items can be returned within 30 days.",
            "Unopened items can be returned within 30 weeks.",
            "Unopened items cannot be returned within 30 days.",
            "Unopened items can be returned within 30 days and return shipping is free.",
        ):
            cases.append(("unmatched wording", policy, claim, [(claim, "not_supported", None, None)]))

        for name, reference, answer, expected in cases:
            with self.subTest(case=name, answer=answer):
                verdicts = check(reference, answer)
                self.assertEqual(
                    [(v.claim, v.status, v.evidence, v.line) for v in verdicts],
                    expected,
                )

        for reference, answer in (("", mixed), (policy, " \n\t")):
            with self.subTest(reference=reference, answer=answer):
                with self.assertRaises(ValueError):
                    check(reference, answer)

    def test_return_window_paraphrases(self):
        rule = "Only unopened items can be returned within {days} days."
        correct = "You have 30 days to return an unopened item."
        changed_condition = "You have 30 days to return an opened item."
        changed_deadline = "You have 60 days to return an unopened item."
        fourteen_days = "You have 14 days to return an unopened item."
        cases = [
            (30, correct, None),
            (30, changed_condition, "Policy line 3 applies to unopened items. The claim says opened"),
            (30, changed_deadline, "Policy line 3 allows 30 days. The claim says 60 days"),
            (
                30,
                "You have 30 days to return an item.",
                "Policy line 3 requires unopened items. The claim omits that eligibility condition",
            ),
            (
                30,
                "You have 30 weeks to return an unopened item.",
                "Policy line 3 allows 30 days. The claim says 30 weeks",
            ),
            (30, fourteen_days, "Policy line 3 allows 30 days. The claim says 14 days"),
            (14, fourteen_days, None),
            (14, correct, "Policy line 3 allows 14 days. The claim says 30 days"),
        ]
        for days, answer, rejection in cases:
            with self.subTest(policy_days=days, answer=answer):
                policy_quote = rule.format(days=days)
                verdict, = check(f"{SHIPPING_RULE}\n\n{policy_quote}", answer)
                self.assertEqual(verdict.claim, answer)
                if rejection is None:
                    self.assertEqual(verdict.status, "supported")
                    self.assertEqual(verdict.evidence, policy_quote)
                    self.assertEqual(verdict.line, 3)
                else:
                    self.assertEqual(verdict.status, "not_supported")
                    self.assertIsNone(verdict.evidence)
                    self.assertIsNone(verdict.line)
                    self.assertEqual(verdict.reason, rejection)

        policy = (EXAMPLES / "return-policy.txt").read_text(encoding="utf-8")
        pair = (EXAMPLES / "return-pair.txt").read_text(encoding="utf-8")
        with self.subTest(case="paired demo"):
            self.assertEqual(
                [(v.claim, v.status) for v in check(policy, pair)],
                [(correct, "supported"), (changed_condition, "not_supported")],
            )

        for reference, answer in (
            (policy + "\n" + rule.format(days=14), correct),
            (policy + "\nUnopened items cannot be returned.", correct),
            (policy.strip() + " Final-sale items are excluded.", correct),
            (policy, "You do not have 30 days to return an unopened item."),
        ):
            with self.subTest(reference=reference, answer=answer):
                verdict, = check(reference, answer)
                self.assertEqual(verdict.status, "not_supported")
                self.assertIsNone(verdict.evidence)
                self.assertIsNone(verdict.line)

    def test_cli(self):
        command = [sys.executable, str(ROOT / "checker.py")]
        policy = EXAMPLES / "policy.txt"
        mixed = EXAMPLES / "mixed.txt"
        result = subprocess.run(
            [*command, str(policy), str(mixed)], capture_output=True, text=True
        )
        with self.subTest(case="mixed"):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual(
                result.stdout,
                f"SUPPORTED: {RETURN_RULE}\n"
                f"  Policy line 1: {RETURN_RULE}\n"
                "NOT SUPPORTED: Return shipping is free.\n"
                "  No standalone policy statement supports this claim.\n",
            )

        with tempfile.TemporaryDirectory() as directory:
            blank = Path(directory) / "blank.txt"
            blank.write_text(" \n", encoding="utf-8")
            invalid = Path(directory) / "invalid.txt"
            invalid.write_bytes(b"\xff")
            missing = Path(directory) / "missing.txt"
            cases = [
                ([], "usage:"),
                ([policy, missing], str(missing)),
                ([invalid, mixed], str(invalid)),
                ([blank, mixed], "reference"),
                ([policy, blank], "answer"),
            ]
            for paths, message in cases:
                with self.subTest(paths=paths):
                    result = subprocess.run(
                        [*command, *(str(path) for path in paths)],
                        capture_output=True,
                        text=True,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
