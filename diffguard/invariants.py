"""Natural-language-to-SQL invariant compiler (deterministic + optional Ollama) with read-only SQL guardrails."""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
    re.IGNORECASE,
)


@dataclass
class InvariantResult:
    invariant: str
    sql: str
    passed: bool
    violations: int
    sample_violations: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "invariant": self.invariant,
            "sql": self.sql,
            "passed": self.passed,
            "violations": self.violations,
            "sample_violations": self.sample_violations,
        }


def validate_readonly_sql(sql: str) -> str:
    """Reject any non-SELECT or mutating SQL before execution."""
    cleaned = sql.strip().rstrip(";")
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise ValueError("Invariant SQL must start with SELECT or WITH.")
    if ";" in cleaned:
        raise ValueError("Multiple SQL statements are not allowed in invariants.")
    if FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Forbidden mutating SQL keyword detected.")
    return cleaned


def compile_invariant_deterministic(text: str, schema_tables: dict[str, list[str]]) -> str:
    """Compile common plain-English migration invariants into read-only SQLite queries returning violating rows."""
    low = text.lower().strip()

    # Pattern 1: "Total <col> per <group_col> [in <table>] should never decrease"
    m = re.search(
        r"total\s+(\w+)\s+per\s+(\w+)(?:\s+(?:in|of)\s+(\w+))?.*(?:never|not)\s+decrease",
        low,
    )
    if m:
        val_col, grp_col, tbl = m.group(1), m.group(2), m.group(3)
        if not tbl:
            for t, cols in schema_tables.items():
                if val_col in cols and (grp_col in cols or f"{grp_col}_id" in cols):
                    tbl = t
                    if grp_col not in cols and f"{grp_col}_id" in cols:
                        grp_col = f"{grp_col}_id"
                    break
        if tbl:
            return (
                f"WITH b AS (SELECT {grp_col} AS k, SUM({val_col}) AS total FROM before_db.{tbl} GROUP BY {grp_col}), "
                f"a AS (SELECT {grp_col} AS k, SUM({val_col}) AS total FROM after_db.{tbl} GROUP BY {grp_col}) "
                f"SELECT b.k AS {grp_col}, b.total AS before_total, COALESCE(a.total, 0) AS after_total "
                f"FROM b LEFT JOIN a ON b.k = a.k WHERE COALESCE(a.total, 0) < b.total"
            )

    # Pattern 2: "Row count of <table> should not decrease"
    m = re.search(r"row\s+count\s+of\s+(\w+).*(?:never|not)\s+decrease", low)
    if m:
        tbl = m.group(1)
        return (
            f"SELECT (SELECT COUNT(*) FROM before_db.{tbl}) AS before_rows, "
            f"(SELECT COUNT(*) FROM after_db.{tbl}) AS after_rows "
            f"WHERE (SELECT COUNT(*) FROM after_db.{tbl}) < (SELECT COUNT(*) FROM before_db.{tbl})"
        )

    # Pattern 3: "Null count of <table>.<col> must be zero" / "No nulls in <table>.<col>"
    m = re.search(r"(?:null\s+count\s+of|no\s+nulls\s+in)\s+(\w+)\.(\w+)", low)
    if m:
        tbl, col = m.group(1), m.group(2)
        return f"SELECT rowid, {col} FROM after_db.{tbl} WHERE {col} IS NULL"

    # Pattern 4: "Sum of <table>.<col> must equal before"
    m = re.search(r"sum\s+of\s+(\w+)\.(\w+).*equal", low)
    if m:
        tbl, col = m.group(1), m.group(2)
        return (
            f"SELECT (SELECT SUM({col}) FROM before_db.{tbl}) AS before_sum, "
            f"(SELECT SUM({col}) FROM after_db.{tbl}) AS after_sum "
            f"WHERE ABS(COALESCE((SELECT SUM({col}) FROM before_db.{tbl}),0) - COALESCE((SELECT SUM({col}) FROM after_db.{tbl}),0)) > 1e-6"
        )

    raise ValueError(
        f"Could not deterministically compile invariant: '{text}'. "
        "Pass raw SQL starting with SELECT/WITH or enable --ollama-model."
    )


def compile_invariant_ollama(
    text: str,
    schema_tables: dict[str, list[str]],
    *,
    model: str = "qwen2.5-coder",
    base_url: str = "http://127.0.0.1:11434",
) -> str:
    """Translate a plain-English invariant to a read-only SQLite query using a local Ollama model."""
    schema_desc = "\n".join(f"- {t}({', '.join(cols)})" for t, cols in schema_tables.items())
    prompt = (
        "Write a single read-only SQLite SELECT query that returns violating rows (0 rows = PASS) "
        "comparing attached schemas `before_db` and `after_db`.\n"
        f"Tables:\n{schema_desc}\nInvariant: {text}\nReturn ONLY SQL, no markdown."
    )
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/api/generate",
        data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8")).get("response", "")
    raw = raw.replace("```sql", "").replace("```", "").strip()
    return validate_readonly_sql(raw)


def evaluate_invariants(
    before_db: str | Path,
    after_db: str | Path,
    invariants: list[str],
    *,
    ollama_model: str = "",
) -> list[InvariantResult]:
    """Compile and execute invariants against attached before_db and after_db snapshots."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("ATTACH DATABASE ? AS before_db", (str(before_db),))
        conn.execute("ATTACH DATABASE ? AS after_db", (str(after_db),))

        tables: dict[str, list[str]] = {}
        for (tbl,) in conn.execute("SELECT name FROM before_db.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            cols = [r[1] for r in conn.execute(f'PRAGMA before_db.table_info("{tbl}")').fetchall()]
            tables[tbl] = cols

        results: list[InvariantResult] = []
        for inv in invariants:
            if re.match(r"^\s*(SELECT|WITH)\b", inv, re.IGNORECASE):
                sql = validate_readonly_sql(inv)
            elif ollama_model:
                sql = compile_invariant_ollama(inv, tables, model=ollama_model)
            else:
                sql = validate_readonly_sql(compile_invariant_deterministic(inv, tables))

            rows = [dict(r) for r in conn.execute(sql).fetchall()]
            results.append(
                InvariantResult(
                    invariant=inv,
                    sql=sql,
                    passed=(len(rows) == 0),
                    violations=len(rows),
                    sample_violations=rows[:5],
                )
            )
        return results
    finally:
        conn.close()
