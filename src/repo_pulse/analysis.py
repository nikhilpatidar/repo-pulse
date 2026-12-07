"""Pure repository health calculations.

The functions here take the immutable records produced by ``repo_pulse.git``
and return immutable results. They never run Git or touch the file system, so
every rule can be tested from in-memory fixtures.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime, timezone
from fnmatch import fnmatchcase

from .models import (
    Activity,
    AnalysisResult,
    Commit,
    ContributorReport,
    ContributorStat,
    Hotspot,
    LargeFile,
    RepositoryData,
    StaleBranch,
    TodoCount,
)

DEFAULT_LARGE_THRESHOLD = 1_000_000
DEFAULT_STALE_DAYS = 90
MARKER_PATTERN = re.compile(r"\b(TODO|FIXME|HACK)\b")
SECONDS_PER_WEEK = 7 * 24 * 60 * 60
MIN_WEEKS = 1.0
UNKNOWN_AUTHOR = "(unknown)"


def as_aware(value: datetime) -> datetime:
    """Return ``value`` as a timezone-aware datetime. Naive values are read as local time."""
    return value if value.tzinfo is not None else value.astimezone()


def commits_since(data: RepositoryData, since: datetime | None = None) -> tuple[Commit, ...]:
    """Return commits authored at or after ``since``, or every commit when ``since`` is None."""
    if since is None:
        return data.commits
    cutoff = as_aware(since)
    return tuple(commit for commit in data.commits if as_aware(commit.authored_at) >= cutoff)


def _excluded(path: str, patterns: Sequence[str]) -> bool:
    """Return True when ``path`` matches any glob in ``patterns`` (``*`` also matches ``/``)."""
    return any(fnmatchcase(path, pattern) for pattern in patterns)


def activity(data: RepositoryData, since: datetime | None = None) -> Activity:
    """Summarize commit volume.

    Commits per week divides the commit count by the span between the first and
    last commit, with the span floored at one week so a single burst of commits
    cannot produce an inflated rate.
    """
    commits = commits_since(data, since)
    if not commits:
        return Activity(0, 0.0, 0, None, None)
    stamps = [as_aware(commit.authored_at) for commit in commits]
    first, last = min(stamps), max(stamps)
    weeks = max((last - first).total_seconds() / SECONDS_PER_WEEK, MIN_WEEKS)
    active_days = len({stamp.date() for stamp in stamps})
    return Activity(len(commits), round(len(commits) / weeks, 2), active_days, first, last)


def _identity(commit: Commit) -> str:
    """Group commits by email, case-insensitively, falling back to the author name."""
    email = commit.email.strip().lower()
    return email or "name:" + commit.author.strip().lower()


def contributors(data: RepositoryData, since: datetime | None = None) -> ContributorReport:
    """Rank contributors by commits and compute the bus factor.

    The bus factor is the smallest number of top-ranked contributors whose
    combined commits are strictly greater than half of all commits in the window.
    """
    commits = commits_since(data, since)
    totals: Counter[str] = Counter(_identity(commit) for commit in commits)
    names: defaultdict[str, Counter[str]] = defaultdict(Counter)
    emails: dict[str, str] = {}
    for commit in commits:
        key = _identity(commit)
        names[key][commit.author.strip() or UNKNOWN_AUTHOR] += 1
        emails.setdefault(key, commit.email.strip().lower())

    total = sum(totals.values())
    stats: list[ContributorStat] = []
    for key, count in totals.items():
        display = min(names[key].items(), key=lambda item: (-item[1], item[0]))[0]
        stats.append(ContributorStat(display, emails[key], count, round(count / total, 4)))
    stats.sort(key=lambda stat: (-stat.commits, stat.name.lower(), stat.email))

    bus_factor: int | None = None
    covered = 0
    for rank, stat in enumerate(stats, start=1):
        covered += stat.commits
        if covered * 2 > total:
            bus_factor = rank
            break
    return ContributorReport(tuple(stats), bus_factor)


def hotspots(
    data: RepositoryData,
    since: datetime | None = None,
    top: int = 10,
    exclude: Sequence[str] = (),
) -> tuple[Hotspot, ...]:
    """Rank files by number of commits that touched them, breaking ties by total churn."""
    tallies: dict[str, list[int]] = {}
    for commit in commits_since(data, since):
        for change in commit.files:
            if _excluded(change.path, exclude):
                continue
            tally = tallies.setdefault(change.path, [0, 0, 0])
            tally[0] += 1
            tally[1] += change.added
            tally[2] += change.removed
    ranked = sorted(
        tallies.items(),
        key=lambda item: (-item[1][0], -(item[1][1] + item[1][2]), item[0]),
    )
    return tuple(Hotspot(path, changes, added, removed) for path, (changes, added, removed) in ranked[:top])


def stale_branches(
    data: RepositoryData,
    days: int = DEFAULT_STALE_DAYS,
    now: datetime | None = None,
) -> tuple[StaleBranch, ...]:
    """Return branches whose tip is at least ``days`` old, plus branches with no readable date."""
    reference = as_aware(now) if now is not None else datetime.now(timezone.utc)
    stale: list[StaleBranch] = []
    for branch in data.branches:
        if branch.last_commit is None:
            stale.append(StaleBranch(branch.name, None, None))
            continue
        last = as_aware(branch.last_commit)
        age = max(0, (reference - last).days)
        if age >= days:
            stale.append(StaleBranch(branch.name, last, age))
    return tuple(sorted(stale, key=lambda branch: branch.name))


def todos(data: RepositoryData, exclude: Sequence[str] = ()) -> tuple[TodoCount, ...]:
    """Count TODO, FIXME, and HACK markers as whole, upper-case words in each text file."""
    found: list[TodoCount] = []
    for path, content in data.file_contents:
        if _excluded(path, exclude):
            continue
        counts = Counter(match.group(1) for match in MARKER_PATTERN.finditer(content))
        total = sum(counts.values())
        if total:
            found.append(TodoCount(path, counts["TODO"], counts["FIXME"], counts["HACK"], total))
    return tuple(sorted(found, key=lambda item: (-item.total, item.path)))


def large_files(
    data: RepositoryData,
    threshold_bytes: int = DEFAULT_LARGE_THRESHOLD,
    exclude: Sequence[str] = (),
) -> tuple[LargeFile, ...]:
    """Return tracked files strictly larger than ``threshold_bytes``, largest first."""
    flagged = [
        (path, size)
        for path, size in data.tracked_files
        if size > threshold_bytes and not _excluded(path, exclude)
    ]
    flagged.sort(key=lambda item: (-item[1], item[0]))
    return tuple(LargeFile(path, size, threshold_bytes) for path, size in flagged)


def analyze(
    data: RepositoryData,
    since: datetime | None = None,
    top: int = 10,
    stale_days: int = DEFAULT_STALE_DAYS,
    large_threshold: int = DEFAULT_LARGE_THRESHOLD,
    exclude: Iterable[str] = (),
    now: datetime | None = None,
) -> AnalysisResult:
    """Run every analysis and return the combined result."""
    patterns = tuple(exclude)
    return AnalysisResult(
        activity=activity(data, since),
        contributors=contributors(data, since),
        hotspots=hotspots(data, since, top, patterns),
        stale_branches=stale_branches(data, stale_days, now),
        todos=todos(data, patterns),
        large_files=large_files(data, large_threshold, patterns),
    )
