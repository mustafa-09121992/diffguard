# Architecture — `diffguard`

## Pipeline

```text
before.db (Pre-Migration) ──┐
                            ├─▶ SQLite ATTACH (before / after)
after.db  (Post-Migration) ─┘         │
                                      ├─▶ Statistical Profiler (diffguard/profiler.py)
                                      │     • Row count deltas & dropped tables/columns
                                      │     • Null-rate spikes (+5% threshold)
                                      │     • String truncation (max_len drop)
                                      │     • Distinct cardinality collapse & numeric mean/sum drift
                                      │
                                      ├─▶ NL-to-SQL Invariant Compiler (diffguard/invariants.py)
                                      │     • Deterministic pattern compiler (offline, zero deps)
                                      │     • Optional local Ollama adapter with read-only SQL guardrail
                                      │     • Executes assertion SQL; returns violating rows (0 = PASS)
                                      │
                                      └─▶ CLI Exit Code (0=PASS, 1=ANOMALY) + HTML Report (diffguard/reporter.py)
```

## Safety Guardrails
Every compiled or LLM-generated SQL invariant passes through `validate_readonly_sql()` which rejects any non-`SELECT`/`WITH` statement or mutating keyword (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `ATTACH`, `PRAGMA`) before touching the attached snapshot databases.
