"""Command-line interface for repo-pulse."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import datetime

from . import __version__
from .analysis import DEFAULT_LARGE_THRESHOLD, DEFAULT_STALE_DAYS, analyze
from .git import GitError, GitReader, parse_iso8601
from .render import (
    ALL_SECTIONS,
    CONTRIBUTORS,
    HEADLINE,
    HOTSPOTS,
    STALE,
    TODOS,
    render,
)

EXIT_OK = 0
EXIT_WARNINGS = 1
EXIT_USAGE = 2

COMMAND_HELP: dict[str, str] = {
    "summary": "headline numbers: activity, bus factor, and warning count",
    "contributors": "commit share per contributor, with the bus factor",
    "hotspots": "files changed most often, with churn",
    "stale-branches": "local branches idle for at least --days",
    "todos": "files containing TODO, FIXME, or HACK markers",
    "report": "every section; add --strict to fail CI on warnings",
}

COMMAND_SECTIONS: dict[str, frozenset[str]] = {
    "summary": frozenset({HEADLINE}),
    "contributors": frozenset({HEADLINE, CONTRIBUTORS}),
    "hotspots": frozenset({HOTSPOTS}),
    "stale-branches": frozenset({STALE}),
    "todos": frozenset({TODOS}),
    "report": ALL_SECTIONS,
}


def _date(value: str) -> datetime:
    """Parse a YYYY-MM-DD or ISO-8601 date. Naive values are interpreted as local time."""
    try:
        parsed = parse_iso8601(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid date {value!r}; use YYYY-MM-DD") from exc
    return parsed if parsed.tzinfo is not None else parsed.astimezone()


def _int_at_least(minimum: int) -> Callable[[str], int]:
    """Return an argparse type that accepts integers greater than or equal to ``minimum``."""

    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
        if number < minimum:
            raise argparse.ArgumentTypeError(f"must be at least {minimum}, got {number}")
        return number

    return parse


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subcommand per report."""
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--repo", default=".", metavar="PATH", help="Git repository to analyze (default: .)")
    shared.add_argument(
        "--since",
        type=_date,
        metavar="DATE",
        help="count only commits authored on or after DATE (YYYY-MM-DD or ISO-8601)",
    )
    shared.add_argument(
        "--top",
        type=_int_at_least(1),
        default=10,
        metavar="N",
        help="rows in ranked lists (default: 10)",
    )
    shared.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="ignore paths matching GLOB in file-based sections; repeat for more patterns",
    )
    shared.add_argument(
        "--large-threshold",
        type=_int_at_least(0),
        default=DEFAULT_LARGE_THRESHOLD,
        metavar="BYTES",
        help="flag tracked files larger than BYTES (default: 1000000)",
    )
    shared.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="output format (default: text)",
    )

    parser = argparse.ArgumentParser(
        prog="repo-pulse",
        description="Analyze the health of a local Git repository.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name, help_text in COMMAND_HELP.items():
        command = commands.add_parser(name, parents=[shared], help=help_text, description=help_text)
        if name in ("stale-branches", "report"):
            command.add_argument(
                "--days",
                type=_int_at_least(0),
                default=DEFAULT_STALE_DAYS,
                metavar="N",
                help="minimum idle days (default: 90)",
            )
        if name == "report":
            command.add_argument(
                "--strict",
                action="store_true",
                help="exit with 1 when any warning is found",
            )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit status.

    Exit codes: 0 success, 1 warnings found with ``report --strict``, 2 usage or
    environment error.
    """
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE

    try:
        data = GitReader(args.repo).collect()
        result = analyze(
            data,
            since=args.since,
            top=args.top,
            stale_days=getattr(args, "days", DEFAULT_STALE_DAYS),
            large_threshold=args.large_threshold,
            exclude=args.exclude,
        )
    except GitError as exc:
        print(f"repo-pulse: error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    print(render(result, args.format, COMMAND_SECTIONS[args.command]))
    if args.command == "report" and args.strict and result.warnings:
        return EXIT_WARNINGS
    return EXIT_OK


def entrypoint() -> None:
    """Console-script entry point."""
    raise SystemExit(main())
