"""Git subprocess boundary.

This is the only module that runs Git or reads the working tree. Every command
uses machine-readable output, a timeout, and a fixed C locale so expected error
messages can be recognized reliably.
"""

from __future__ import annotations

import os
import stat
import subprocess
from datetime import datetime
from pathlib import Path

from .models import Branch, Commit, FileChange, RepositoryData

COMMIT_MARKER = "\x1e"
FIELD_SEPARATOR = "\x1f"
DEFAULT_TIMEOUT = 120.0
DEFAULT_MAX_SCAN_BYTES = 5_000_000
BINARY_PROBE_BYTES = 8_000
NO_COMMITS_MESSAGE = "does not have any commits"


class GitError(RuntimeError):
    """Base class for expected Git collection errors."""


class GitNotFoundError(GitError):
    """The git executable is not available."""


class NotRepositoryError(GitError):
    """The path does not exist or is not inside a Git work tree."""


class GitCommandError(GitError):
    """A Git command failed or timed out."""


def parse_iso8601(text: str) -> datetime:
    """Parse an ISO-8601 timestamp, including a trailing ``Z`` for UTC.

    Git prints ``Z`` for UTC offsets. Python 3.10's ``fromisoformat`` rejects that
    suffix, so it is rewritten to ``+00:00`` first. Raises ``ValueError`` on bad input.
    """
    cleaned = text.strip()
    if cleaned[-1:] in ("Z", "z"):
        cleaned = cleaned[:-1] + "+00:00"
    return datetime.fromisoformat(cleaned)


def _parse_timestamp(text: str) -> datetime | None:
    """Parse a timestamp printed by Git, or return None when it cannot be read."""
    try:
        return parse_iso8601(text)
    except ValueError:
        return None


def _parse_numstat(line: str) -> FileChange | None:
    """Parse one ``--numstat`` line. Binary files print ``-`` and count as zero lines."""
    parts = line.split("\t", 2)
    if len(parts) != 3:
        return None
    added, removed, path = parts
    return FileChange(
        path,
        int(added) if added.isdigit() else 0,
        int(removed) if removed.isdigit() else 0,
    )


def _read_scannable_text(path: Path) -> str | None:
    """Return the decoded contents of a text file, or None for binary or unreadable files."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:BINARY_PROBE_BYTES]:
        return None
    return data.decode("utf-8", errors="replace")


class GitReader:
    """Collects commits, local branches, and checked-out files from one repository.

    The reader always works from the top of the work tree, even when constructed
    with a subdirectory, so paths from ``git log`` and ``git ls-files`` agree.
    """

    def __init__(
        self,
        repo: str | Path = ".",
        *,
        timeout: float = DEFAULT_TIMEOUT,
        max_scan_bytes: int = DEFAULT_MAX_SCAN_BYTES,
    ) -> None:
        start = Path(repo)
        if not start.is_dir():
            raise NotRepositoryError(f"repository path does not exist or is not a directory: {repo}")
        self.start = start.resolve()
        self.timeout = timeout
        self.max_scan_bytes = max_scan_bytes
        self.root = self.start
        self.root = Path(self._git(["rev-parse", "--show-toplevel"]).strip())

    def _git(self, args: list[str], *, tolerate: tuple[str, ...] = ()) -> str:
        """Run one Git command from the work-tree root and return its stdout.

        ``tolerate`` lists stderr fragments that mean "nothing to report" (for
        example an unborn branch); those return an empty string instead of failing.
        """
        env = {**os.environ, "LC_ALL": "C", "LANG": "C"}
        command = ["git", "-c", "core.quotepath=off", *args]
        try:
            proc = subprocess.run(
                command,
                cwd=self.root,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise GitNotFoundError("git is not installed or is not on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitCommandError(f"git {args[0]} timed out after {self.timeout:.0f} seconds") from exc
        if proc.returncode == 0:
            return proc.stdout
        message = proc.stderr.strip()
        lowered = message.lower()
        if any(fragment in lowered for fragment in tolerate):
            return ""
        if "not a git repository" in lowered:
            raise NotRepositoryError(f"not a Git repository: {self.start}")
        raise GitCommandError(message or f"git {args[0]} failed with exit code {proc.returncode}")

    def collect(self) -> RepositoryData:
        """Collect every reachable commit, every local branch, and the checked-out files.

        Date filtering is intentionally left to the analysis layer so that all
        commands share one definition of "authored on or after".
        """
        tracked, contents = self._working_tree_files()
        return RepositoryData(
            commits=self._commits(),
            branches=self._branches(),
            tracked_files=tracked,
            file_contents=contents,
        )

    def _commits(self) -> tuple[Commit, ...]:
        """Read commits from all refs except stashes, with per-file line counts."""
        raw = self._git(
            [
                "log",
                "--exclude=refs/stash",
                "--all",
                "--no-renames",
                "--numstat",
                "--format=%x1e%H%x1f%an%x1f%ae%x1f%aI",
            ],
            tolerate=(NO_COMMITS_MESSAGE,),
        )
        commits: list[Commit] = []
        for record in raw.split(COMMIT_MARKER):
            lines = record.strip("\n").split("\n")
            header = lines[0].split(FIELD_SEPARATOR)
            if len(header) != 4:
                continue
            authored_at = _parse_timestamp(header[3])
            if authored_at is None:
                continue
            files = tuple(change for change in (_parse_numstat(line) for line in lines[1:]) if change)
            commits.append(Commit(header[0], header[1], header[2], authored_at, files))
        return tuple(commits)

    def _branches(self) -> tuple[Branch, ...]:
        """Read local branch names and the committer date of each tip."""
        raw = self._git(
            ["for-each-ref", "--format=%(refname:lstrip=2)\t%(committerdate:iso-strict)", "refs/heads/"]
        )
        branches: list[Branch] = []
        for line in raw.splitlines():
            name, _, stamp = line.partition("\t")
            if name:
                branches.append(Branch(name, _parse_timestamp(stamp)))
        return tuple(branches)

    def _working_tree_files(self) -> tuple[tuple[tuple[str, int], ...], tuple[tuple[str, str], ...]]:
        """List tracked regular files with their sizes, and read the text ones under the size cap.

        Symlinks, submodules, and files deleted from the work tree are skipped.
        Binary files are listed for size checks but never read for markers.
        """
        raw = self._git(["ls-files", "-z"])
        tracked: list[tuple[str, int]] = []
        contents: list[tuple[str, str]] = []
        for relative in raw.split("\0"):
            if not relative:
                continue
            path = self.root / relative
            try:
                info = os.lstat(path)
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            tracked.append((relative, info.st_size))
            if info.st_size <= self.max_scan_bytes:
                text = _read_scannable_text(path)
                if text is not None:
                    contents.append((relative, text))
        return tuple(tracked), tuple(contents)
