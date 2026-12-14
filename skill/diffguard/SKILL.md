---
name: diffguard
description: Verify SQLite database migrations before deployment by comparing pre- and post-migration snapshots for null spikes, string truncation, numeric drift, and plain-English SQL invariants. Use when the user asks to verify a migration, diff two SQLite databases, check for silent data corruption, or generate a migration verification report.
---

# diffguard — SQLite Migration & Data-Integrity Verifier

Use this skill to catch silent data corruption (null spikes, string truncation, numeric drift, row-count drops, and broken business invariants) between a pre-migration (`before.db`) and post-migration (`after.db`) SQLite snapshot before deploying.

## Safety Guarantees

- **100% Local & Zero External Dependencies:** Runs on Python 3.10+ stdlib only; no database rows leave the machine.
- **Strict Read-Only SQL Guardrails:** Rejects any mutating SQL (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `ATTACH`, `PRAGMA`) before touching snapshot databases.

## Operating Protocol

1. **Locate the two SQLite snapshots** (`before.db` and `after.db`), or run the built-in corruption demo:
   ```bash
   python3 scripts/run_diffguard.py demo --json --html migration_report.html
   ```
2. **Run verification with `--json`** and user-specified plain-English `--invariant` rules:
   ```bash
   python3 scripts/run_diffguard.py verify <before.db> <after.db> \
     --invariant "Total revenue per user should never decrease after migration" \
     --invariant "No nulls in users.email" \
     --json \
     --html migration_report.html
   ```
3. **Interpret the exit code & JSON output:**
   - Exit `0`: Clean migration — zero anomalies and all invariants passed.
   - Exit `1`: Data corruption or invariant violation detected — block deployment and present the table of findings.
4. **Present a clear migration verdict** covering row-count deltas, column anomalies (`null_spike`, `string_truncation`, `numeric_drift`), invariant pass/fail counts, and the generated HTML report path.

## References

- Plain-English invariant patterns & JSON schema: [`references/invariants.md`](references/invariants.md)
