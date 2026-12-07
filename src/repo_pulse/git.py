"""Git subprocess boundary. No other module invokes Git."""
from __future__ import annotations
import os, subprocess
from datetime import datetime
from pathlib import Path
from typing import Iterable
from .models import Branch, Commit, FileChange, RepositoryData

class GitError(RuntimeError):
    """Base class for expected Git collection errors."""
class GitNotFoundError(GitError):
    """Git executable is not available."""
class NotRepositoryError(GitError):
    """The requested path is not inside a Git repository."""
class GitCommandError(GitError):
    """A Git command failed unexpectedly."""

class GitReader:
    """Read machine-readable repository data with bounded subprocess calls."""
    def __init__(self, repo: str | Path = ".", timeout: float = 15.0) -> None:
        self.repo = Path(repo).resolve()
        self.timeout = timeout
    def _run(self, args: Iterable[str], check: bool = True) -> str:
        try:
            proc = subprocess.run(["git", *args], cwd=self.repo, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=self.timeout)
        except FileNotFoundError as exc:
            raise GitNotFoundError("git is not installed or is not on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise GitCommandError("git command timed out") from exc
        if check and proc.returncode:
            message = proc.stderr.strip()
            if "not a git repository" in message.lower():
                raise NotRepositoryError(f"{self.repo} is not a Git repository")
            raise GitCommandError(message or "git command failed")
        return proc.stdout
    def collect(self, since: datetime | None = None) -> RepositoryData:
        self._run(["rev-parse", "--git-dir"])
        args = ["log", "--all", "--date=iso-strict", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1e", "--numstat"]
        if since:
            args.extend([f"--since={since.isoformat()}"])
        raw = self._run(args, check=False)
        commits: list[Commit] = []
        for record in raw.split("\x1e"):
            record = record.strip("\n")
            if record.startswith("\x1e"): record = record[1:]
            if not record: continue
            lines = record.splitlines(); header = lines[0].split("\x1f")
            if len(header) != 4: continue
            changes = []
            for line in lines[1:]:
                parts = line.split("\t", 2)
                if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
                    changes.append(FileChange(parts[2], int(parts[0]), int(parts[1])))
            try: authored = datetime.fromisoformat(header[3])
            except ValueError: continue
            commits.append(Commit(header[0], header[1], header[2], authored, tuple(changes)))
        refs = self._run(["for-each-ref", "--format=%(refname:short)%x1f%(committerdate:iso-strict)", "refs/heads/"], check=False)
        branches = []
        for line in refs.splitlines():
            parts = line.split("\x1f", 1)
            if len(parts) != 2: continue
            try: last = datetime.fromisoformat(parts[1])
            except ValueError: last = None
            branches.append(Branch(parts[0], last))
        files_raw = self._run(["ls-files", "-z"], check=False)
        tracked = []
        for path in files_raw.split("\0"):
            if path:
                try: tracked.append((path, (self.repo / path).stat().st_size))
                except OSError: pass
        contents = []
        for path, _ in tracked:
            try: contents.append((path, (self.repo / path).read_text(encoding="utf-8", errors="replace")))
            except OSError: pass
        return RepositoryData(tuple(commits), tuple(branches), tuple(tracked), tuple(contents))
