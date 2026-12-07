"""Shared test helpers: import path setup and throwaway Git repositories."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

CLI_ENV = {**os.environ, "PYTHONPATH": str(SRC_DIR)}


def run_cli(*args: str, cwd: str | Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run the CLI in a child process, exactly as a user would."""
    return subprocess.run(
        [sys.executable, "-m", "repo_pulse", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=CLI_ENV,
        cwd=cwd,
        check=False,
    )


class FixtureRepo:
    """A Git repository whose commits carry the exact dates the test asks for."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.mkdir(parents=True, exist_ok=True)
        self._git("init", "-q", "-b", "main")

    def _git(self, *args: str, env: dict[str, str] | None = None) -> str:
        isolated = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "LC_ALL": "C",
            **(env or {}),
        }
        proc = subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.path,
            env=isolated,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        return proc.stdout

    def commit(
        self,
        message: str,
        *,
        when: str,
        author: str = "Dev",
        email: str = "dev@example.com",
        files: dict[str, str | bytes] | None = None,
    ) -> str:
        """Write ``files``, commit everything with author and committer date ``when``."""
        for name, content in (files or {}).items():
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_text(content, encoding="utf-8")
        self._git("add", "-A")
        self._git(
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            message,
            env={
                "GIT_AUTHOR_NAME": author,
                "GIT_AUTHOR_EMAIL": email,
                "GIT_AUTHOR_DATE": when,
                "GIT_COMMITTER_NAME": author,
                "GIT_COMMITTER_EMAIL": email,
                "GIT_COMMITTER_DATE": when,
            },
        )
        return self._git("rev-parse", "HEAD").strip()

    def branch(self, name: str, ref: str = "HEAD") -> None:
        """Create a branch at ``ref``. Its stale-age is the committer date of that commit."""
        self._git("branch", name, ref)
