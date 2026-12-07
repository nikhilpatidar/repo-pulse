"""Immutable records shared by Git collection, analysis, and rendering."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class FileChange:
    """Lines added and removed for one path in one commit. Binary files report zero."""

    path: str
    added: int
    removed: int


@dataclass(frozen=True)
class Commit:
    """One commit reachable from a branch, tag, or remote-tracking ref."""

    sha: str
    author: str
    email: str
    authored_at: datetime
    files: tuple[FileChange, ...] = ()


@dataclass(frozen=True)
class Branch:
    """A local branch and the committer date of its tip, if it could be read."""

    name: str
    last_commit: datetime | None


@dataclass(frozen=True)
class RepositoryData:
    """Everything the analysis needs, collected once from Git and the working tree."""

    commits: tuple[Commit, ...] = ()
    branches: tuple[Branch, ...] = ()
    tracked_files: tuple[tuple[str, int], ...] = ()
    file_contents: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Activity:
    """Commit volume and the time window it covers."""

    commit_count: int
    commits_per_week: float
    active_days: int
    first_commit: datetime | None
    last_commit: datetime | None


@dataclass(frozen=True)
class ContributorStat:
    """Commit count and share for one contributor identity."""

    name: str
    email: str
    commits: int
    share: float


@dataclass(frozen=True)
class ContributorReport:
    """Ranked contributors and the bus factor derived from them."""

    contributors: tuple[ContributorStat, ...]
    bus_factor: int | None


@dataclass(frozen=True)
class Hotspot:
    """A file ranked by how often it changed."""

    path: str
    changes: int
    added: int
    removed: int


@dataclass(frozen=True)
class StaleBranch:
    """A local branch that has not moved for at least the configured number of days."""

    name: str
    last_commit: datetime | None
    age_days: int | None


@dataclass(frozen=True)
class TodoCount:
    """Marker counts for one file."""

    path: str
    todo: int
    fixme: int
    hack: int
    total: int


@dataclass(frozen=True)
class LargeFile:
    """A tracked file whose working-tree size exceeds the threshold."""

    path: str
    size_bytes: int
    threshold_bytes: int


@dataclass(frozen=True)
class AnalysisResult:
    """The complete analysis. ``warnings`` counts stale branches, large files, and TODO files."""

    activity: Activity
    contributors: ContributorReport
    hotspots: tuple[Hotspot, ...]
    stale_branches: tuple[StaleBranch, ...]
    todos: tuple[TodoCount, ...]
    large_files: tuple[LargeFile, ...]
    warnings: int = field(init=False)

    def __post_init__(self) -> None:
        total = len(self.stale_branches) + len(self.large_files) + len(self.todos)
        object.__setattr__(self, "warnings", total)
