#!/usr/bin/env python3
"""Self-contained skill launcher for diffguard (works installed or straight from repo)."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running directly from the repository without `pip install`
REPO_ROOT = Path(__file__).resolve().parents[3]
if (REPO_ROOT / "diffguard").is_dir() and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from diffguard.cli import build_parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
