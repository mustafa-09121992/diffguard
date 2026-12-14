# Agensi.io Marketplace Listing — `diffguard`

- **Title:** `diffguard — SQLite Migration & Silent Data-Corruption Verifier`
- **Tagline:** Catch null spikes, string truncation, numeric drift, and broken plain-English SQL invariants across pre- and post-migration SQLite snapshots before you ship.
- **Supported Agents:** Claude Code, Codex, Cursor
- **Runtime:** Python 3.10+ (zero external dependencies, 100% local, strict read-only SQL guardrails)
- **Suggested Pricing:** `$5`–`$9` one-time (or Free for reach + paid pro bundle with `ast-merge` & `deadcode-reaper`)

## Description

Database migrations rarely fail with loud SQL errors — the most dangerous ones succeed silently while truncating strings, introducing NULL spikes, or dropping revenue totals.

**`diffguard`** equips your coding agent with a deterministic, read-only SQLite migration verifier:
- **Statistical Column Profiler:** Compares row counts, null rates, string `max_len` truncation, distinct cardinality, and numeric sums across `before.db` and `after.db`.
- **Plain-English Invariants → Read-Only SQL:** Write business rules in English (*"Total revenue per user should never decrease after migration"*, *"No nulls in users.email"*) and get deterministic SQL verification with strict read-only guardrails (`DROP`/`DELETE`/`UPDATE`/`INSERT`/`PRAGMA` rejected).
- **Machine-Readable `--json` + Dark-Mode HTML Report:** Agents parse exact findings automatically and hand you a shareable HTML audit report + CI exit codes (`0` clean / `1` corruption detected).

## Example Agent Prompts

1. *"Run diffguard's built-in migration demo and summarize the anomalies it caught."*
2. *"Compare `snapshots/pre_v4.db` and `snapshots/post_v4.db` with diffguard and enforce that `No nulls in users.email` and `Row count of orders should not decrease`."*
3. *"Generate an HTML migration verification report for our latest staging SQLite snapshot and tell me if it's safe to deploy."*
