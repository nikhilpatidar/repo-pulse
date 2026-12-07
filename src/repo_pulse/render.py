"""Text, Markdown, and JSON renderers for an :class:`AnalysisResult`."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict
from datetime import date, datetime

from .models import AnalysisResult

HEADLINE = "headline"
CONTRIBUTORS = "contributors"
HOTSPOTS = "hotspots"
STALE = "stale"
TODOS = "todos"
LARGE = "large"
ALL_SECTIONS = frozenset({HEADLINE, CONTRIBUTORS, HOTSPOTS, STALE, TODOS, LARGE})
FORMATS = ("text", "json", "markdown")


def render(
    result: AnalysisResult,
    fmt: str = "text",
    sections: Iterable[str] = ALL_SECTIONS,
) -> str:
    """Render ``result`` in ``fmt``.

    ``sections`` limits text and Markdown output. JSON always carries the full
    analysis, so its schema and warning count never depend on the subcommand.
    """
    chosen = frozenset(sections)
    if fmt == "json":
        return render_json(result)
    if fmt == "text":
        return render_text(result, chosen)
    if fmt == "markdown":
        return render_markdown(result, chosen)
    raise ValueError(f"unknown output format: {fmt!r}")


def _day(value: datetime | None) -> str:
    return value.date().isoformat() if value else "n/a"


def _bus_factor(result: AnalysisResult) -> str:
    factor = result.contributors.bus_factor
    return str(factor) if factor is not None else "n/a"


def _cell(value: object) -> str:
    """Escape a value for a Markdown table cell."""
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def _encode(value: object) -> str:
    if isinstance(value, datetime | date):
        return value.isoformat()
    raise TypeError(f"value is not JSON serializable: {type(value).__name__}")


def render_json(result: AnalysisResult) -> str:
    """Render the complete analysis as JSON with sorted keys."""
    return json.dumps(asdict(result), indent=2, sort_keys=True, default=_encode)


def render_text(result: AnalysisResult, sections: Iterable[str] = ALL_SECTIONS) -> str:
    """Render plain-text sections for a terminal."""
    chosen = frozenset(sections)
    activity = result.activity
    lines: list[str] = []
    if HEADLINE in chosen:
        lines += [
            "Repository health",
            f"Commits: {activity.commit_count}",
            f"Commits/week: {activity.commits_per_week:.2f}",
            f"Active days: {activity.active_days}",
            f"First commit: {_day(activity.first_commit)}",
            f"Last commit: {_day(activity.last_commit)}",
            f"Bus factor: {_bus_factor(result)}",
            f"Warnings: {result.warnings}",
        ]
    if CONTRIBUTORS in chosen:
        rows = [
            f"  {stat.name} <{stat.email}>: {stat.commits} ({stat.share:.1%})"
            for stat in result.contributors.contributors
        ]
        lines += _text_block("Contributors", rows)
    if HOTSPOTS in chosen:
        rows = [
            f"  {spot.path}: {spot.changes} {_plural(spot.changes, 'change')} (+{spot.added}/-{spot.removed})"
            for spot in result.hotspots
        ]
        lines += _text_block("Hotspots", rows)
    if STALE in chosen:
        rows = [
            f"  {branch.name}: last commit {_day(branch.last_commit)}, {_age(branch.age_days)} idle"
            for branch in result.stale_branches
        ]
        lines += _text_block("Stale branches", rows)
    if TODOS in chosen:
        rows = [
            f"  {item.path}: TODO {item.todo}, FIXME {item.fixme}, HACK {item.hack}" for item in result.todos
        ]
        lines += _text_block("TODO markers", rows)
    if LARGE in chosen:
        rows = [f"  {item.path}: {item.size_bytes:,} bytes" for item in result.large_files]
        lines += _text_block("Large files", rows)
    return "\n".join(lines).lstrip("\n")


def _text_block(title: str, rows: list[str]) -> list[str]:
    return ["", title, *(rows or ["  none"])]


def _plural(count: int, word: str) -> str:
    return word if count == 1 else word + "s"


def _age(days: int | None) -> str:
    return f"{days} days" if days is not None else "unknown"


def render_markdown(result: AnalysisResult, sections: Iterable[str] = ALL_SECTIONS) -> str:
    """Render Markdown with tables for a README, a pull request, or a CI summary."""
    chosen = frozenset(sections)
    activity = result.activity
    lines: list[str] = []
    if HEADLINE in chosen:
        lines += [
            "# Repository health",
            "",
            f"- Commits: **{activity.commit_count}**",
            f"- Commits per week: **{activity.commits_per_week:.2f}**",
            f"- Active days: **{activity.active_days}**",
            f"- Bus factor: **{_bus_factor(result)}**",
            f"- Warnings: **{result.warnings}**",
            "",
        ]
    if CONTRIBUTORS in chosen:
        rows = [
            f"| {_cell(stat.name)} | {_cell(stat.email)} | {stat.commits} | {stat.share:.1%} |"
            for stat in result.contributors.contributors
        ]
        lines += _md_table(
            "Contributors",
            ["| Contributor | Email | Commits | Share |", "|---|---|---:|---:|"],
            rows,
        )
    if HOTSPOTS in chosen:
        rows = [
            f"| {_cell(spot.path)} | {spot.changes} | {spot.added} | {spot.removed} |"
            for spot in result.hotspots
        ]
        lines += _md_table(
            "Hotspots",
            ["| File | Changes | Added | Removed |", "|---|---:|---:|---:|"],
            rows,
        )
    if STALE in chosen:
        rows = [
            f"- `{_cell(branch.name)}`: last commit {_day(branch.last_commit)}, {_age(branch.age_days)} idle"
            for branch in result.stale_branches
        ]
        lines += _md_table("Stale branches", [], rows)
    if TODOS in chosen:
        rows = [f"| {_cell(item.path)} | {item.todo} | {item.fixme} | {item.hack} |" for item in result.todos]
        lines += _md_table(
            "TODO markers",
            ["| File | TODO | FIXME | HACK |", "|---|---:|---:|---:|"],
            rows,
        )
    if LARGE in chosen:
        rows = [f"| {_cell(item.path)} | {item.size_bytes:,} |" for item in result.large_files]
        lines += _md_table("Large files", ["| File | Size (bytes) |", "|---|---:|"], rows)
    return "\n".join(lines).rstrip() + "\n"


def _md_table(title: str, header: list[str], rows: list[str]) -> list[str]:
    if not rows:
        return [f"## {title}", "", "_None found._", ""]
    return [f"## {title}", "", *header, *rows, ""]
