"""Deterministic tests for diffguard statistical profiling, NL-to-SQL invariants, and SQL guardrails."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from diffguard.cli import _seed_demo_snapshots
from diffguard.invariants import evaluate_invariants, validate_readonly_sql
from diffguard.profiler import profile_databases
from diffguard.reporter import render_html_report


class TestDiffGuard(unittest.TestCase):
    def test_detects_null_spike_truncation_and_revenue_invariant_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, after = _seed_demo_snapshots(Path(tmp))
            diffs = profile_databases(before, after)
            kinds = {a.kind for d in diffs for a in d.anomalies}
            self.assertIn("null_spike", kinds)
            self.assertIn("string_truncation", kinds)
            self.assertIn("distribution_drift", kinds)

            inv_results = evaluate_invariants(
                before,
                after,
                [
                    "Total revenue per user should never decrease after migration",
                    "Row count of orders should not decrease",
                    "No nulls in users.email",
                ],
            )
            self.assertFalse(inv_results[0].passed)
            self.assertEqual(inv_results[0].violations, 1)
            self.assertTrue(inv_results[1].passed)
            self.assertFalse(inv_results[2].passed)

            html_doc = render_html_report(diffs, inv_results)
            self.assertIn("ANOMALIES DETECTED", html_doc)
            self.assertIn("string_truncation", html_doc)

    def test_readonly_sql_guardrail_rejects_mutations(self):
        with self.assertRaises(ValueError):
            validate_readonly_sql("DROP TABLE users")
        with self.assertRaises(ValueError):
            validate_readonly_sql("SELECT 1; DELETE FROM users")
        self.assertEqual(validate_readonly_sql("SELECT 1;"), "SELECT 1")


if __name__ == "__main__":
    unittest.main()
