"""Integration tests for the Git boundary, run against throwaway repositories."""

import os
import tempfile
import unittest
from pathlib import Path

from support import FixtureRepo

from repo_pulse.git import GitReader, NotRepositoryError
from repo_pulse.models import FileChange

FIRST = "2024-01-01T10:00:00+0000"
SECOND = "2024-02-01T10:00:00+0000"


class GitReaderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def fixture(self, name="repo"):
        return FixtureRepo(self.root / name)

    def test_collects_commits_with_numstat_and_author_identity(self):
        repo = self.fixture()
        repo.commit("first", when=FIRST, author="Ada", email="ada@example.com", files={"a.py": "x = 1\n"})
        repo.commit(
            "second",
            when=SECOND,
            author="Grace",
            email="grace@example.com",
            files={"a.py": "x = 2\ny = 3\n"},
        )
        data = GitReader(repo.path).collect()
        self.assertEqual([c.author for c in data.commits], ["Grace", "Ada"])
        self.assertEqual(data.commits[0].email, "grace@example.com")
        self.assertEqual(data.commits[0].files, (FileChange("a.py", 2, 1),))

    def test_empty_repository_yields_no_data(self):
        data = GitReader(self.fixture().path).collect()
        self.assertEqual(data.commits, ())
        self.assertEqual(data.branches, ())
        self.assertEqual(data.tracked_files, ())

    def test_binary_change_counts_as_one_change_without_lines(self):
        repo = self.fixture()
        repo.commit("add blob", when=FIRST, files={"blob.bin": b"\x00\x01\x02"})
        data = GitReader(repo.path).collect()
        self.assertEqual(data.commits[0].files, (FileChange("blob.bin", 0, 0),))

    def test_non_ascii_author_names_survive_the_round_trip(self):
        repo = self.fixture()
        repo.commit("unicode", when=FIRST, author="Zoë Ångström", email="zoe@example.com")
        data = GitReader(repo.path).collect()
        self.assertEqual(data.commits[0].author, "Zoë Ångström")

    def test_subdirectory_uses_repository_root_paths(self):
        repo = self.fixture()
        repo.commit("nested", when=FIRST, files={"pkg/mod.py": "# TODO: split\n"})
        data = GitReader(repo.path / "pkg").collect()
        self.assertIn(("pkg/mod.py", 14), data.tracked_files)
        self.assertIn(("pkg/mod.py", "# TODO: split\n"), data.file_contents)
        self.assertEqual(data.commits[0].files[0].path, "pkg/mod.py")

    def test_binary_files_are_listed_but_not_scanned(self):
        repo = self.fixture()
        repo.commit(
            "mixed",
            when=FIRST,
            files={"data.bin": b"\x00TODO\x00", "notes.txt": "TODO here\n"},
        )
        data = GitReader(repo.path).collect()
        self.assertIn("data.bin", dict(data.tracked_files))
        self.assertEqual([path for path, _ in data.file_contents], ["notes.txt"])

    def test_files_over_scan_limit_are_listed_but_not_read(self):
        repo = self.fixture()
        repo.commit("long", when=FIRST, files={"long.txt": "TODO " * 50})
        data = GitReader(repo.path, max_scan_bytes=10).collect()
        self.assertIn("long.txt", dict(data.tracked_files))
        self.assertEqual(data.file_contents, ())

    @unittest.skipIf(os.name == "nt", "symlink creation needs extra privileges on Windows")
    def test_symlinks_are_neither_listed_nor_read(self):
        repo = self.fixture()
        repo.commit("base", when=FIRST, files={"notes.txt": "TODO\n"})
        os.symlink("notes.txt", repo.path / "link.txt")
        repo.commit("add link", when=SECOND)
        data = GitReader(repo.path).collect()
        self.assertNotIn("link.txt", dict(data.tracked_files))
        self.assertNotIn("link.txt", [path for path, _ in data.file_contents])

    def test_branch_names_keep_their_slashes(self):
        repo = self.fixture()
        repo.commit("base", when=FIRST, files={"a.txt": "a\n"})
        repo.branch("feature/login")
        names = [branch.name for branch in GitReader(repo.path).collect().branches]
        self.assertEqual(sorted(names), ["feature/login", "main"])

    def test_branch_timestamp_comes_from_branch_tip(self):
        repo = self.fixture()
        repo.commit("base", when=FIRST, files={"a.txt": "a\n"})
        repo.branch("old")
        branches = {b.name: b for b in GitReader(repo.path).collect().branches}
        self.assertEqual(branches["old"].last_commit.year, 2024)

    def test_utc_commits_with_git_z_suffix_are_parsed(self):
        # Git prints "Z" for +0000 offsets; this used to be dropped on Python 3.10.
        repo = self.fixture()
        repo.commit("utc", when=FIRST, files={"a.txt": "a\n"})
        data = GitReader(repo.path).collect()
        self.assertEqual(len(data.commits), 1)
        self.assertEqual(data.commits[0].authored_at.utcoffset().total_seconds(), 0)
        self.assertEqual(data.branches[0].last_commit.year, 2024)

    def test_missing_path_is_a_repository_error(self):
        with self.assertRaisesRegex(NotRepositoryError, "does not exist"):
            GitReader(self.root / "missing")

    def test_plain_directory_is_not_a_repository(self):
        with self.assertRaisesRegex(NotRepositoryError, "not a Git repository"):
            GitReader(self.root)


if __name__ == "__main__":
    unittest.main()
