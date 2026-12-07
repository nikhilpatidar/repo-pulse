"""Text, Markdown, and JSON renderers."""
from __future__ import annotations
import json
from dataclasses import asdict
from datetime import datetime
from .models import AnalysisResult

def _jsonable(result: AnalysisResult) -> dict:
    value = asdict(result)
    def convert(obj):
        if isinstance(obj, datetime): return obj.isoformat()
        if isinstance(obj, dict): return {k: convert(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)): return [convert(v) for v in obj]
        return obj
    return convert(value)

def render_json(result: AnalysisResult) -> str: return json.dumps(_jsonable(result), indent=2, sort_keys=True)
def render_text(result: AnalysisResult) -> str:
    a = result.activity; c = result.contributors
    lines = ["Repository health", f"Commits: {a.commit_count}", f"Commits/week: {a.commits_per_week:.2f}", f"Active days: {a.active_days}", f"Bus factor: {c.bus_factor if c.bus_factor is not None else 'n/a'}", "", "Contributors"]
    lines += [f"  {x.name} <{x.email}>: {x.commits} ({x.share:.1%})" for x in c.contributors]
    lines += ["", "Hotspots"] + [f"  {x.path}: {x.changes} changes (+{x.added}/-{x.removed})" for x in result.hotspots]
    lines += ["", "Stale branches"] + [f"  {x.name}: {x.age_days if x.age_days is not None else 'unknown'} days" for x in result.stale_branches]
    lines += ["", "TODO markers"] + [f"  {x.path}: TODO {x.todo}, FIXME {x.fixme}, HACK {x.hack}" for x in result.todos]
    lines += ["", "Large files"] + [f"  {x.path}: {x.size_bytes} bytes" for x in result.large_files]
    return "\n".join(lines)
def render_markdown(result: AnalysisResult) -> str:
    a = result.activity; lines = ["# Repository health", "", f"- Commits: **{a.commit_count}**", f"- Commits per week: **{a.commits_per_week:.2f}**", f"- Active days: **{a.active_days}**", f"- Bus factor: **{result.contributors.bus_factor if result.contributors.bus_factor is not None else 'n/a'}**", "", "## Contributors", "", "| Contributor | Commits | Share |", "|---|---:|---:|"]
    lines += [f"| {x.name} <{x.email}> | {x.commits} | {x.share:.1%} |" for x in result.contributors.contributors]
    lines += ["", "## Hotspots", "", "| File | Changes | Added | Removed |", "|---|---:|---:|---:|"] + [f"| {x.path} | {x.changes} | {x.added} | {x.removed} |" for x in result.hotspots]
    lines += ["", "## Stale branches", ""] + [f"- `{x.name}`: {x.age_days if x.age_days is not None else 'unknown'} days" for x in result.stale_branches]
    lines += ["", "## TODO markers", ""] + [f"- `{x.path}`: TODO {x.todo}, FIXME {x.fixme}, HACK {x.hack}" for x in result.todos]
    lines += ["", "## Large files", ""] + [f"- `{x.path}`: {x.size_bytes} bytes" for x in result.large_files]
    return "\n".join(lines)
def render(result: AnalysisResult, fmt: str) -> str:
    return {"json": render_json, "markdown": render_markdown, "text": render_text}[fmt](result)
