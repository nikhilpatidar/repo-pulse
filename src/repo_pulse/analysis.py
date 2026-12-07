"""Pure repository health calculations."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import datetime, timezone
from .models import *

def _commits(data: RepositoryData, since: datetime | None) -> tuple[Commit, ...]:
    return tuple(c for c in data.commits if since is None or c.authored_at >= since)

def activity(data: RepositoryData, since: datetime | None = None) -> Activity:
    commits = _commits(data, since)
    days = {c.authored_at.date() for c in commits}
    if not commits: return Activity(0, 0.0, 0, None, None)
    first, last = min(c.authored_at for c in commits), max(c.authored_at for c in commits)
    weeks = max((last - first).total_seconds() / 604800, 1 / 7)
    return Activity(len(commits), round(len(commits) / weeks, 2), len(days), first, last)

def contributors(data: RepositoryData, since: datetime | None = None) -> ContributorReport:
    counts: Counter[tuple[str, str]] = Counter((c.author, c.email) for c in _commits(data, since)); total = sum(counts.values())
    stats = tuple(ContributorStat(n, e, count, round(count / total, 4)) for (n, e), count in counts.most_common())
    covered = 0; factor = None
    if total:
        for index, item in enumerate(stats, 1):
            covered += item.commits
            if covered / total > 0.5: factor = index; break
    return ContributorReport(stats, factor)

def hotspots(data: RepositoryData, since: datetime | None = None, top: int = 10) -> tuple[Hotspot, ...]:
    values: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for commit in _commits(data, since):
        for change in commit.files:
            values[change.path][0] += 1; values[change.path][1] += change.added; values[change.path][2] += change.removed
    return tuple(Hotspot(path, *values[path]) for path in sorted(values, key=lambda p: (-values[p][0], p))[:top])

def stale_branches(data: RepositoryData, days: int = 90, now: datetime | None = None) -> tuple[StaleBranch, ...]:
    now = now or datetime.now(timezone.utc); result = []
    for branch in data.branches:
        if branch.last_commit is None: age = None
        else:
            last = branch.last_commit
            if last.tzinfo is None: last = last.replace(tzinfo=timezone.utc)
            age = max(0, (now - last).days)
        if age is None or age >= days: result.append(StaleBranch(branch.name, branch.last_commit, age))
    return tuple(sorted(result, key=lambda x: x.name))

def todos(data: RepositoryData) -> tuple[TodoCount, ...]:
    result = []
    for path, content in data.file_contents:
        counts = {key: content.upper().count(key) for key in ("TODO", "FIXME", "HACK")}; total = sum(counts.values())
        if total: result.append(TodoCount(path, counts["TODO"], counts["FIXME"], counts["HACK"], total))
    return tuple(sorted(result, key=lambda x: (-x.total, x.path)))

def large_files(data: RepositoryData, threshold_bytes: int = 1_000_000) -> tuple[LargeFile, ...]:
    return tuple(LargeFile(path, size, threshold_bytes) for path, size in sorted(data.tracked_files, key=lambda x: (-x[1], x[0])) if size > threshold_bytes)

def analyze(data: RepositoryData, since: datetime | None = None, top: int = 10, stale_days: int = 90, large_threshold: int = 1_000_000) -> AnalysisResult:
    return AnalysisResult(activity(data, since), contributors(data, since), hotspots(data, since, top), stale_branches(data, stale_days), todos(data), large_files(data, large_threshold))
