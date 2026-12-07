"""Command-line interface."""
from __future__ import annotations
import argparse, sys
from datetime import datetime
from .analysis import analyze
from .git import GitError, GitReader
from .render import render

def _date(value: str) -> datetime:
    try: return datetime.fromisoformat(value)
    except ValueError as exc: raise argparse.ArgumentTypeError(f"invalid date: {value} (use YYYY-MM-DD)") from exc

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="repo-pulse", description="Analyze the health of a local Git repository."); sub = p.add_subparsers(dest="command", required=True)
    for name in ("summary", "hotspots", "contributors", "stale-branches", "todos", "report"):
        cmd = sub.add_parser(name); cmd.add_argument("--repo", default="."); cmd.add_argument("--since", type=_date); cmd.add_argument("--top", type=int, default=10); cmd.add_argument("--format", choices=("text", "json", "markdown"), default="text")
        if name == "stale-branches": cmd.add_argument("--days", type=int, default=90)
        if name == "report": cmd.add_argument("--strict", action="store_true")
    return p

def main(argv: list[str] | None = None) -> int:
    p = parser()
    try: args = p.parse_args(argv)
    except SystemExit as exc: return int(exc.code)
    try:
        data = GitReader(args.repo).collect(args.since); result = analyze(data, args.since, args.top, getattr(args, "days", 90)); output = result
        if args.command == "summary": output = result
        elif args.command == "hotspots": result = result.__class__(result.activity, result.contributors, result.hotspots, (), (), ()); output = result
        elif args.command == "contributors": result = result.__class__(result.activity, result.contributors, (), (), (), ()); output = result
        elif args.command == "stale-branches": result = result.__class__(result.activity, result.contributors, (), result.stale_branches, (), ()); output = result
        elif args.command == "todos": result = result.__class__(result.activity, result.contributors, (), (), result.todos, ()); output = result
        print(render(output, args.format))
        return 1 if args.command == "report" and args.strict and result.warnings else 0
    except GitError as exc:
        print(str(exc), file=sys.stderr); return 2

def entrypoint() -> None: raise SystemExit(main())
