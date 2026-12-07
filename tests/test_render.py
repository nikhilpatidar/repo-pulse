"""Tests for text, Markdown, and JSON rendering."""

import json
import unittest
from datetime import datetime, timezone

from support import FixtureRepo  # noqa: F401  (also sets up sys.path)

from repo_pulse.analysis import analyze
from repo_pulse.models import Branch, Commit, FileChange, RepositoryData
from repo_pulse.render import ALL_SECTIONS, render, render_json

UTC = timezone.utc


def sample_result(author="Ada"):
    commits = (
        Commit(
            "1", author, "ada@example.com", datetime(2024, 1, 1, tzinfo=UTC), (FileChange("a|b.py", 2, 1),)
        ),
        Commit(
            "2", "Grace", "grace@example.com", datetime(2024, 1, 9, tzinfo=UTC), (FileChange("c.py", 1, 0),)
        ),
    )
    data = RepositoryData(
        commits=commits,
        branches=(Branch("stale", datetime(2023, 1, 1, tzinfo=UTC)),),
        tracked_files=(("huge.bin", 2_000_000),),
        file_contents=(("c.py", "TODO fix\nHACK\n"),),
    )
    return analyze(data, now=datetime(2024, 2, 1, tzinfo=UTC))


class TextRenderTests(unittest.TestCase):
    def test_summary_shows_only_headline(self):
        text = render(sample_result(), "text", {"headline"})
        self.assertIn("Bus factor:", text)
        self.assertNotIn("Hotspots", text)
        self.assertNotIn("Contributors", text)

    def test_full_report_contains_every_section(self):
        text = render(sample_result(), "text", ALL_SECTIONS)
        for heading in ("Contributors", "Hotspots", "Stale branches", "TODO markers", "Large files"):
            self.assertIn(heading, text)

    def test_empty_section_says_none(self):
        text = render(sample_result(), "text", {"large"})
        self.assertIn("Large files\n  huge.bin: 2,000,000 bytes", text)
        self.assertNotIn("Stale branches", text)
        empty = render(analyze(RepositoryData()), "text", {"stale"})
        self.assertIn("Stale branches\n  none", empty)

    def test_headline_on_empty_repository_uses_placeholders(self):
        text = render(analyze(RepositoryData()), "text", {"headline"})
        self.assertIn("Bus factor: n/a", text)
        self.assertIn("First commit: n/a", text)


class MarkdownRenderTests(unittest.TestCase):
    def test_pipes_in_paths_are_escaped_inside_tables(self):
        text = render(sample_result(), "markdown", {"hotspots"})
        self.assertIn(r"| a\|b.py | 1 | 2 | 1 |", text)

    def test_empty_sections_say_none_found(self):
        text = render(analyze(RepositoryData()), "markdown", {"todos"})
        self.assertIn("## TODO markers", text)
        self.assertIn("_None found._", text)

    def test_output_ends_with_single_newline(self):
        text = render(sample_result(), "markdown")
        self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))


class JsonRenderTests(unittest.TestCase):
    def test_json_is_complete_regardless_of_sections(self):
        payload = json.loads(render(sample_result(), "json", {"headline"}))
        for key in (
            "activity",
            "contributors",
            "hotspots",
            "stale_branches",
            "todos",
            "large_files",
            "warnings",
        ):
            self.assertIn(key, payload)
        self.assertEqual(payload["warnings"], 3)

    def test_timestamps_are_iso_strings(self):
        payload = json.loads(render_json(sample_result()))
        self.assertEqual(payload["activity"]["first_commit"], "2024-01-01T00:00:00+00:00")

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(ValueError):
            render(sample_result(), "xml")


if __name__ == "__main__":
    unittest.main()
