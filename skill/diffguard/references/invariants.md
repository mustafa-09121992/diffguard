# diffguard Invariants & Output Reference

## Plain-English Invariant Patterns (Offline Deterministic Compiler)

| Plain-English Rule | What It Checks |
|---|---|
| `"No nulls in <table>.<column>"` | Fails if any row in `after.db` has `NULL` in `<column>`. |
| `"Row count of <table> should not decrease"` | Fails if `COUNT(*)` in `after.db` is lower than `before.db`. |
| `"Total <metric> per <group_col> should never decrease after migration"` | Compares per-group sums between `before.db` and `after.db` and flags any group whose sum dropped. |
| Direct read-only SQL (`SELECT ...`) | Any custom read-only `SELECT` returning violating rows (0 rows = `PASS`, ≥1 rows = `FAIL`). |

Optional local LLM fallback: pass `--ollama-model <model>` to translate arbitrary natural-language invariants into read-only SQL (still enforced by the strict read-only SQL guardrail).

## JSON Output Schema (`--json`)

```json
{
  "tables": [
    {
      "table": "users",
      "rows_before": 4,
      "rows_after": 4,
      "anomalies": [
        {
          "column": "email",
          "kind": "null_spike",
          "severity": "HIGH",
          "message": "Null rate increased from 0.0% to 25.0%"
        }
      ]
    }
  ],
  "invariants": [
    {
      "invariant": "No nulls in users.email",
      "passed": false,
      "violations": 1,
      "sql": "SELECT ..."
    }
  ]
}
```

## Exit Codes

- `0` — Zero anomalies and all invariants passed.
- `1` — One or more statistical anomalies or invariant violations detected.
