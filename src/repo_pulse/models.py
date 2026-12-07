"""Immutable data contracts shared by Git collection, analysis, and rendering."""
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

@dataclass(frozen=True)
class Commit:
    sha: str
    author: str
    email: str
    authored_at: datetime
    files: tuple["FileChange", ...] = ()

@dataclass(frozen=True)
class FileChange:
    path: str
    added: int
    removed: int

@dataclass(frozen=True)
class Branch:
    name: str
    last_commit: Optional[datetime]

@dataclass(frozen=True)
class RepositoryData:
    commits: tuple[Commit, ...] = ()
    branches: tuple[Branch, ...] = ()
    tracked_files: tuple[tuple[str, int], ...] = ()
    file_contents: tuple[tuple[str, str], ...] = ()

@dataclass(frozen=True)
class Activity:
    commit_count: int
    commits_per_week: float
    active_days: int
    first_commit: Optional[datetime]
    last_commit: Optional[datetime]

@dataclass(frozen=True)
class ContributorStat:
    name: str
    email: str
    commits: int
    share: float

@dataclass(frozen=True)
class ContributorReport:
    contributors: tuple[ContributorStat, ...]
    bus_factor: Optional[int]

@dataclass(frozen=True)
class Hotspot:
    path: str
    changes: int
    added: int
    removed: int

@dataclass(frozen=True)
class StaleBranch:
    name: str
    last_commit: Optional[datetime]
    age_days: Optional[int]

@dataclass(frozen=True)
class TodoCount:
    path: str
    todo: int
    fixme: int
    hack: int
    total: int

@dataclass(frozen=True)
class LargeFile:
    path: str
    size_bytes: int
    threshold_bytes: int

@dataclass(frozen=True)
class AnalysisResult:
    activity: Activity
    contributors: ContributorReport
    hotspots: tuple[Hotspot, ...]
    stale_branches: tuple[StaleBranch, ...]
    todos: tuple[TodoCount, ...]
    large_files: tuple[LargeFile, ...]
    warnings: int = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "warnings", len(self.stale_branches) + len(self.large_files) + len(self.todos))
