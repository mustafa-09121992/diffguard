# diffguard

**Natural-Language-to-SQL Data Diff & Migration Verifier** — catches silent data corruption (null spikes, string truncation, numeric drift, broken invariants) across pre- and post-migration database snapshots before you deploy.

## Features
- **Statistical Column Profiler** — Automatically compares row counts, null rates, string `max_len` truncation, distinct cardinality, and numeric sums across SQLite snapshots.
- **Natural-Language-to-SQL Invariants** — Translates plain-English rules (*"Total revenue per user should never decrease after migration"*) into read-only SQL assertions via an offline deterministic compiler or optional local Ollama LLM (`--ollama-model`).
- **Strict Read-Only SQL Guardrails** — Rejects any mutating SQL (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `PRAGMA`) before touching snapshot databases.
- **HTML Migration Report & CI Exit Codes** — Generates a self-contained dark-mode verification report and exits non-zero when anomalies or invariant violations are detected.

## Quickstart
```bash
# Run the built-in migration-corruption demo and generate an HTML report
python3 -m diffguard demo --html migration_report.html

# Verify two real SQLite snapshots with plain-English invariants
python3 -m diffguard verify before.db after.db \
  --invariant "Total revenue per user should never decrease after migration" \
  --invariant "No nulls in users.email" \
  --html report.html
```

## Use as an AI Agent Skill (Claude Code / Codex / Cursor / Agensi.io)
This repository ships with a ready-to-use Agent Skill package:
- Root skill manifest: [`SKILL.md`](SKILL.md)
- Self-contained marketplace bundle: [`skill/diffguard/`](skill/diffguard/) (`SKILL.md`, `scripts/run_diffguard.py`, `references/invariants.md`, and `LISTING.md`)

```bash
# Run via the self-contained skill launcher (JSON output for agents)
python3 skill/diffguard/scripts/run_diffguard.py demo --json --html migration_report.html
```

## Tests
```bash
python3 -m unittest discover -s tests -v
```

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the profiling pipeline and SQL safety guardrails.

## License
MIT
