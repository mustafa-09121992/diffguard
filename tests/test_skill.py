from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_SCRIPT = REPO_ROOT / "skill" / "diffguard" / "scripts" / "run_diffguard.py"


class TestDiffguardAgentSkill(unittest.TestCase):
    def test_skill_manifests_have_valid_frontmatter(self) -> None:
        for rel in ("SKILL.md", "skill/diffguard/SKILL.md"):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{rel} missing YAML frontmatter")
            self.assertIn("name: diffguard", text)
            self.assertIn("description:", text)

    def test_skill_launcher_demo_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SKILL_SCRIPT), "demo", "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertIn("tables", payload)
        self.assertIn("invariants", payload)
        self.assertTrue(any(t["anomalies"] for t in payload["tables"]))

    def test_skill_launcher_verify_clean_and_corrupted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            before = td / "before.db"
            after_ok = td / "after_ok.db"
            after_bad = td / "after_bad.db"

            for db_path, email in ((before, "a@x.io"), (after_ok, "a@x.io"), (after_bad, None)):
                conn = sqlite3.connect(db_path)
                conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT)")
                conn.execute("INSERT INTO users VALUES (1, ?)", (email,))
                conn.commit()
                conn.close()

            ok_proc = subprocess.run(
                [sys.executable, str(SKILL_SCRIPT), "verify", str(before), str(after_ok), "--invariant", "No nulls in users.email", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
            ok_data = json.loads(ok_proc.stdout)
            self.assertTrue(all(i["passed"] for i in ok_data["invariants"]))

            bad_proc = subprocess.run(
                [sys.executable, str(SKILL_SCRIPT), "verify", str(before), str(after_bad), "--invariant", "No nulls in users.email", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad_proc.returncode, 1)
            bad_data = json.loads(bad_proc.stdout)
            self.assertFalse(bad_data["invariants"][0]["passed"])


if __name__ == "__main__":
    unittest.main()
