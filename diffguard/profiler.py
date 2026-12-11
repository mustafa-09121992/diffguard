"""Statistical column profiler and silent-anomaly detector across two SQLite snapshots."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Anomaly:
    severity: str  # "CRITICAL" | "WARN"
    table: str
    column: str
    kind: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "table": self.table,
            "column": self.column,
            "kind": self.kind,
            "message": self.message,
        }


@dataclass
class TableDiff:
    table: str
    rows_before: int
    rows_after: int
    columns_checked: int
    anomalies: list[Anomaly] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "table": self.table,
            "rows_before": self.rows_before,
            "rows_after": self.rows_after,
            "columns_checked": self.columns_checked,
            "anomalies": [a.to_dict() for a in self.anomalies],
        }


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _list_tables(conn: sqlite3.Connection, schema: str) -> list[str]:
    rows = conn.execute(
        f"SELECT name FROM {schema}.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def _list_columns(conn: sqlite3.Connection, schema: str, table: str) -> list[tuple[str, str]]:
    rows = conn.execute(f"PRAGMA {schema}.table_info({_quote_ident(table)})").fetchall()
    return [(r[1], (r[2] or "").upper()) for r in rows]


def _profile_column(conn: sqlite3.Connection, schema: str, table: str, col: str) -> dict[str, Any]:
    qt = _quote_ident(table)
    qc = _quote_ident(col)
    row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN {qc} IS NULL THEN 1 ELSE 0 END) AS null_count,
            COUNT(DISTINCT {qc}) AS distinct_count,
            MAX(LENGTH(CAST({qc} AS TEXT))) AS max_len,
            AVG(CASE WHEN typeof({qc}) IN ('integer','real') THEN {qc} END) AS num_avg,
            SUM(CASE WHEN typeof({qc}) IN ('integer','real') THEN {qc} END) AS num_sum
        FROM {schema}.{qt}
        """
    ).fetchone()
    total = row[0] or 0
    nulls = row[1] or 0
    return {
        "total": total,
        "null_rate": (nulls / total) if total > 0 else 0.0,
        "nulls": nulls,
        "distinct": row[2] or 0,
        "max_len": row[3] or 0,
        "num_avg": row[4],
        "num_sum": row[5],
    }


def profile_databases(before_db: str | Path, after_db: str | Path) -> list[TableDiff]:
    """Compare all shared tables and columns across two SQLite snapshots."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("ATTACH DATABASE ? AS before_db", (str(before_db),))
        conn.execute("ATTACH DATABASE ? AS after_db", (str(after_db),))

        before_tables = set(_list_tables(conn, "before_db"))
        after_tables = set(_list_tables(conn, "after_db"))
        diffs: list[TableDiff] = []

        for table in sorted(before_tables | after_tables):
            if table not in after_tables:
                diffs.append(
                    TableDiff(
                        table=table,
                        rows_before=0,
                        rows_after=0,
                        columns_checked=0,
                        anomalies=[Anomaly("CRITICAL", table, "*", "table_dropped", f"Table '{table}' existed before migration but was dropped.")],
                    )
                )
                continue
            if table not in before_tables:
                continue

            qt = _quote_ident(table)
            rows_before = conn.execute(f"SELECT COUNT(*) FROM before_db.{qt}").fetchone()[0]
            rows_after = conn.execute(f"SELECT COUNT(*) FROM after_db.{qt}").fetchone()[0]
            anomalies: list[Anomaly] = []

            if rows_before > 0 and rows_after < rows_before:
                pct_drop = ((rows_before - rows_after) / rows_before) * 100.0
                anomalies.append(
                    Anomaly(
                        "CRITICAL" if pct_drop >= 5.0 else "WARN",
                        table,
                        "*",
                        "row_drop",
                        f"Row count decreased from {rows_before} to {rows_after} (-{pct_drop:.1f}%).",
                    )
                )

            cols_before = dict(_list_columns(conn, "before_db", table))
            cols_after = dict(_list_columns(conn, "after_db", table))
            shared_cols = [c for c in cols_before if c in cols_after]

            for dropped_col in sorted(set(cols_before) - set(cols_after)):
                anomalies.append(
                    Anomaly("WARN", table, dropped_col, "column_dropped", f"Column '{dropped_col}' was dropped in post-migration schema.")
                )

            for col in shared_cols:
                pb = _profile_column(conn, "before_db", table, col)
                pa = _profile_column(conn, "after_db", table, col)

                # 1. Null-rate spike (>5 percentage points)
                if pa["null_rate"] - pb["null_rate"] >= 0.05:
                    anomalies.append(
                        Anomaly(
                            "CRITICAL",
                            table,
                            col,
                            "null_spike",
                            f"Null rate spiked from {pb['null_rate']*100:.1f}% to {pa['null_rate']*100:.1f}%.",
                        )
                    )

                # 2. String truncation (max_len dropped by >= 25% when original >= 12 chars)
                if pb["max_len"] >= 12 and pa["max_len"] > 0 and pa["max_len"] <= pb["max_len"] * 0.75:
                    anomalies.append(
                        Anomaly(
                            "CRITICAL",
                            table,
                            col,
                            "string_truncation",
                            f"Max string length shrank from {pb['max_len']} to {pa['max_len']} chars (possible truncation).",
                        )
                    )

                # 3. Distinct cardinality collapse
                if pb["distinct"] >= 5 and pa["distinct"] <= max(1, int(pb["distinct"] * 0.4)):
                    anomalies.append(
                        Anomaly(
                            "WARN",
                            table,
                            col,
                            "cardinality_collapse",
                            f"Distinct values collapsed from {pb['distinct']} to {pa['distinct']}.",
                        )
                    )

                # 4. Numeric sum/mean drift (>10% drop)
                if pb["num_sum"] is not None and pa["num_sum"] is not None and pb["num_sum"] > 0:
                    delta_pct = ((pa["num_sum"] - pb["num_sum"]) / pb["num_sum"]) * 100.0
                    if delta_pct <= -10.0:
                        anomalies.append(
                            Anomaly(
                                "CRITICAL",
                                table,
                                col,
                                "distribution_drift",
                                f"Numeric sum dropped by {abs(delta_pct):.1f}% ({pb['num_sum']:.2f} -> {pa['num_sum']:.2f}).",
                            )
                        )

            diffs.append(
                TableDiff(
                    table=table,
                    rows_before=rows_before,
                    rows_after=rows_after,
                    columns_checked=len(shared_cols),
                    anomalies=anomalies,
                )
            )
        return diffs
    finally:
        conn.close()
