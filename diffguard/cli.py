"""Command-line interface and built-in migration anomaly demo for diffguard."""

from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
from pathlib import Path

from .invariants import evaluate_invariants
from .profiler import profile_databases
from .reporter import render_html_report


def _seed_demo_snapshots(tmp_dir: Path) -> tuple[Path, Path]:
    before = tmp_dir / "before.db"
    after = tmp_dir / "after.db"

    c1 = sqlite3.connect(before)
    c1.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, bio TEXT);
        INSERT INTO users VALUES
          (1, 'alice@acme.io', 'Staff distributed systems engineer working on storage engines'),
          (2, 'bob@acme.io',   'Principal ML infrastructure architect building vector search'),
          (3, 'carol@acme.io', 'Senior security researcher focused on zero-knowledge vaults'),
          (4, 'dave@acme.io',  'Backend reliability engineer building chaos testing proxies');

        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, revenue REAL);
        INSERT INTO orders VALUES
          (101, 1, 120.0), (102, 1, 80.0),
          (103, 2, 350.0),
          (104, 3, 95.0);
        """
    )
    c1.commit()
    c1.close()

    # Post-migration snapshot with 3 realistic silent corruptions:
    # 1) Null spike on users.email (25% NULL)
    # 2) String truncation on users.bio (cut to 24 chars)
    # 3) Dropped revenue on user_id=2 (350 -> 210)
    c2 = sqlite3.connect(after)
    c2.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, bio TEXT);
        INSERT INTO users VALUES
          (1, 'alice@acme.io', 'Staff distributed system'),
          (2, NULL,            'Principal ML infrastruct'),
          (3, 'carol@acme.io', 'Senior security research'),
          (4, 'dave@acme.io',  'Backend reliability engi');

        CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, revenue REAL);
        INSERT INTO orders VALUES
          (101, 1, 120.0), (102, 1, 80.0),
          (103, 2, 210.0),
          (104, 3, 95.0);
        """
    )
    c2.commit()
    c2.close()
    return before, after


def _run_verification(before: Path, after: Path, invariants: list[str], *, ollama_model: str, html_out: str, as_json: bool) -> int:
    diffs = profile_databases(before, after)
    inv_results = evaluate_invariants(before, after, invariants, ollama_model=ollama_model)

    if html_out:
        Path(html_out).write_text(render_html_report(diffs, inv_results), encoding="utf-8")

    if as_json:
        print(json.dumps({"tables": [d.to_dict() for d in diffs], "invariants": [i.to_dict() for i in inv_results]}, indent=2))
    else:
        for d in diffs:
            print(f"Table {d.table}: {d.rows_before} -> {d.rows_after} rows ({len(d.anomalies)} anomaly/anomalies)")
            for a in d.anomalies:
                print(f"  [{a.severity}] {a.column} ({a.kind}): {a.message}")
        for i in inv_results:
            tag = "PASS" if i.passed else f"FAIL ({i.violations} violation(s))"
            print(f"Invariant [{tag}]: {i.invariant}")
            print(f"  SQL: {i.sql}")

    has_issues = any(d.anomalies for d in diffs) or any(not i.passed for i in inv_results)
    return 1 if has_issues else 0


def cmd_verify(args: argparse.Namespace) -> int:
    return _run_verification(
        Path(args.before),
        Path(args.after),
        args.invariant or [],
        ollama_model=args.ollama_model,
        html_out=args.html,
        as_json=args.json,
    )


def cmd_demo(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        before, after = _seed_demo_snapshots(Path(tmp))
        invariants = [
            "Total revenue per user should never decrease after migration",
            "Row count of orders should not decrease",
            "No nulls in users.email",
        ]
        code = _run_verification(
            before,
            after,
            invariants,
            ollama_model="",
            html_out=args.html,
            as_json=args.json,
        )
        if args.html:
            print(f"HTML report written to: {args.html}")
        return code if args.strict else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="diffguard", description="Data diff and natural-language-to-SQL migration verifier.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ver = sub.add_parser("verify", help="Compare two SQLite snapshots and evaluate invariants")
    p_ver.add_argument("before", help="Path to pre-migration SQLite database")
    p_ver.add_argument("after", help="Path to post-migration SQLite database")
    p_ver.add_argument("--invariant", action="append", default=[], help="Plain-English invariant or read-only SQL assertion")
    p_ver.add_argument("--ollama-model", default="", help="Optional local Ollama model for NL-to-SQL translation")
    p_ver.add_argument("--html", default="", help="Write HTML verification report to path")
    p_ver.add_argument("--json", action="store_true")
    p_ver.set_defaults(func=cmd_verify)

    p_demo = sub.add_parser("demo", help="Run a realistic migration-corruption demo and optionally output HTML report")
    p_demo.add_argument("--html", default="", help="Write HTML verification report to path")
    p_demo.add_argument("--json", action="store_true")
    p_demo.add_argument("--strict", action="store_true", help="Exit 1 when demo anomalies are detected")
    p_demo.set_defaults(func=cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
