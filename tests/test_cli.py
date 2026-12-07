"""End-to-end tests that run the CLI against real Git repositories."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from support import FixtureRepo, run_cli

from repo_pulse import __version__
from repo_pulse.cli import main

FIRST = "2024-01-01T10:00:00+0000"
LATER = "2024-06-01T10:00:00+0000"


def build_repo(root: Path, *, dirty: bool) -> FixtureRepo:
    repo = FixtureRepo(root)
    repo.commit("init", when=FIRST, author="Ada", email="ada@example.com", files={"app.py": "print(1)\n"})
    files = {"app.py": "print(2)\n# FIXME: refactor\n"} if dirty else {"app.py": "print(2)\n"}
    repo.commit("more", when=LATER, author="Grace", email="grace@example.com", files=files)
    if dirty:
        repo.commit("blob", when=LATER, files={"big.bin": b"\x00" * 1_100_000})
    return repo


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dirty = build_repo(Path(cls._tmp.name) / "dirty", dirty=True)
        cls.clean = build_repo(Path(cls._tmp.name) / "clean", dirty=False)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_every_subcommand_and_format_succeeds(self):
        commands = ["summary", "contributors", "hotspots", "stale-branches", "todos", "report"]
        for command in commands:
            for fmt in ("text", "json", "markdown"):
                with self.subTest(command=command, format=fmt):
                    code, out, _ = self.run_main(command, "--repo", str(self.dirty.path), "--format", fmt)
                    self.assertEqual(code, 0)
                    self.assertTrue(out.strip())

    def test_json_output_has_stable_schema(self):
        _, out, _ = self.run_main("hotspots", "--repo", str(self.dirty.path), "--format", "json")
        payload = json.loads(out)
        self.assertEqual(payload["hotspots"][0]["path"], "app.py")
        self.assertEqual(payload["hotspots"][0]["changes"], 2)

    def test_summary_text_omits_detail_sections(self):
        _, out, _ = self.run_main("summary", "--repo", str(self.dirty.path))
        self.assertIn("Bus factor: 2", out)
        self.assertNotIn("Hotspots", out)

    def test_strict_report_exits_one_when_warnings_exist(self):
        code, _, _ = self.run_main("report", "--strict", "--repo", str(self.dirty.path), "--days", "100000")
        self.assertEqual(code, 1)

    def test_strict_report_exits_zero_on_clean_repository(self):
        code, _, _ = self.run_main("report", "--strict", "--repo", str(self.clean.path), "--days", "100000")
        self.assertEqual(code, 0)

    def test_report_without_strict_exits_zero_even_with_warnings(self):
        code, _, _ = self.run_main("report", "--repo", str(self.dirty.path), "--days", "100000")
        self.assertEqual(code, 0)

    def test_since_accepts_a_plain_date(self):
        _, all_out, _ = self.run_main("summary", "--format", "json", "--repo", str(self.dirty.path))
        code, out, err = self.run_main(
            "summary", "--format", "json", "--since", "2024-03-01", "--repo", str(self.dirty.path)
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["activity"]["commit_count"], 2)
        self.assertEqual(json.loads(all_out)["activity"]["commit_count"], 3)

    def test_large_threshold_flag_changes_warnings(self):
        code, out, _ = self.run_main(
            "report",
            "--repo",
            str(self.dirty.path),
            "--format",
            "json",
            "--large-threshold",
            "2000000",
            "--days",
            "100000",
        )
        self.assertEqual(json.loads(out)["large_files"], [])
        self.assertEqual(code, 0)

    def test_exclude_flag_removes_paths_from_hotspots(self):
        _, out, _ = self.run_main(
            "hotspots", "--repo", str(self.dirty.path), "--format", "json", "--exclude", "app.py"
        )
        paths = [item["path"] for item in json.loads(out)["hotspots"]]
        self.assertEqual(paths, ["big.bin"])

    def test_invalid_date_is_a_usage_error(self):
        code, _, err = self.run_main("summary", "--since", "yesterday", "--repo", str(self.clean.path))
        self.assertEqual(code, 2)
        self.assertIn("invalid date", err)

    def test_top_must_be_positive(self):
        code, _, err = self.run_main("summary", "--top", "0", "--repo", str(self.clean.path))
        self.assertEqual(code, 2)
        self.assertIn("must be at least 1", err)

    def test_missing_repository_is_a_clear_usage_error(self):
        code, _, err = self.run_main("summary", "--repo", "/definitely/not/here")
        self.assertEqual(code, 2)
        self.assertIn("repository path does not exist", err)

    def test_plain_directory_is_a_clear_usage_error(self):
        with tempfile.TemporaryDirectory() as plain:
            code, _, err = self.run_main("summary", "--repo", plain)
        self.assertEqual(code, 2)
        self.assertIn("not a Git repository", err)

    def test_version_flag(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--version"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), f"repo-pulse {__version__}")

    def test_module_entry_point_runs_in_a_child_process(self):
        result = run_cli("summary", "--repo", str(self.clean.path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Repository health", result.stdout)


if __name__ == "__main__":
    unittest.main()
