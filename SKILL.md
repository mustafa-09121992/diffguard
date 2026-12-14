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

1. **Locate the two SQLite snapshots** (`before.db` and `after.db`). If the user wants a quick demonstration first, run the built-in demo:
   ```bash
   python3 -m diffguard demo --json --html migration_report.html
   ```
2. **Run verification with `--json`** (and any plain-English `--invariant` rules supplied by the user):
   ```bash
   python3 -m diffguard verify <before.db> <after.db> \
     --invariant "Total revenue per user should never decrease after migration" \
     --invariant "No nulls in users.email" \
     --json \
     --html migration_report.html
   ```
   *(If `diffguard` is not installed in the active Python environment, invoke `python3 skill/diffguard/scripts/run_diffguard.py ...` instead.)*
3. **Interpret the exit code & JSON payload:**
   - Exit `0`: No statistical anomalies and all invariants passed — safe to deploy.
   - Exit `1`: One or more anomalies or invariant violations detected — **block deployment** and report each finding.
4. **Report concisely to the user:**
   - Summarize table row-count deltas and each detected anomaly (`severity`, `column`, `kind`, `message`).
   - List each invariant (`PASS` / `FAIL`, violation count, and generated read-only SQL).
   - Link the generated HTML report if `--html` was requested.

## Reference

- Supported plain-English invariant patterns and JSON output schema: [`skill/diffguard/references/invariants.md`](skill/diffguard/references/invariants.md)
