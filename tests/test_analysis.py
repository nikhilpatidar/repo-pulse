"""Unit tests for the pure analysis layer, using in-memory fixtures."""

import unittest
from datetime import datetime, timedelta, timezone

from support import FixtureRepo  # noqa: F401  (also sets up sys.path)

from repo_pulse.analysis import (
    activity,
    analyze,
    contributors,
    hotspots,
    large_files,
    stale_branches,
    todos,
)
from repo_pulse.models import Branch, Commit, FileChange, RepositoryData

UTC = timezone.utc


def commit(sha, author, email, when, *changes):
    """Build a commit from ISO text and (path, added, removed) tuples."""
    files = tuple(FileChange(path, added, removed) for path, added, removed in changes)
    return Commit(sha, author, email, datetime.fromisoformat(when), files)


def repo_data(commits=(), branches=(), tracked=(), contents=()):
    return RepositoryData(tuple(commits), tuple(branches), tuple(tracked), tuple(contents))


class ActivityTests(unittest.TestCase):
    def test_empty_history_is_all_zero(self):
        result = activity(repo_data())
        self.assertEqual((result.commit_count, result.commits_per_week, result.active_days), (0, 0.0, 0))
        self.assertIsNone(result.first_commit)

    def test_single_commit_rate_uses_one_week_floor(self):
        data = repo_data([commit("a", "A", "a@x", "2024-01-01T00:00:00+00:00")])
        self.assertEqual(activity(data).commits_per_week, 1.0)

    def test_burst_of_commits_does_not_inflate_rate(self):
        commits = [commit(str(i), "A", "a@x", f"2024-01-01T00:0{i}:00+00:00") for i in range(9)]
        self.assertEqual(activity(repo_data(commits)).commits_per_week, 9.0)

    def test_rate_and_active_days_over_a_span(self):
        data = repo_data(
            [
                commit("1", "A", "a@x", "2024-01-01T10:00:00+00:00"),
                commit("2", "A", "a@x", "2024-01-08T10:00:00+00:00"),
                commit("3", "A", "a@x", "2024-01-15T10:00:00+00:00"),
            ]
        )
        result = activity(data)
        self.assertEqual(result.active_days, 3)
        self.assertEqual(result.commits_per_week, 1.5)

    def test_naive_since_is_compared_safely(self):
        data = repo_data(
            [
                commit("1", "A", "a@x", "2024-01-01T10:00:00+00:00"),
                commit("2", "A", "a@x", "2024-03-01T10:00:00+00:00"),
            ]
        )
        result = activity(data, since=datetime(2024, 2, 1))
        self.assertEqual(result.commit_count, 1)


class ContributorTests(unittest.TestCase):
    def test_dominant_author_has_bus_factor_one(self):
        data = repo_data(
            [
                commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00"),
                commit("2", "A", "a@x", "2024-01-02T00:00:00+00:00"),
                commit("3", "B", "b@x", "2024-01-03T00:00:00+00:00"),
            ]
        )
        self.assertEqual(contributors(data).bus_factor, 1)

    def test_exact_half_is_not_enough_coverage(self):
        data = repo_data(
            [
                commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00"),
                commit("2", "A", "a@x", "2024-01-02T00:00:00+00:00"),
                commit("3", "B", "b@x", "2024-01-03T00:00:00+00:00"),
                commit("4", "B", "b@x", "2024-01-04T00:00:00+00:00"),
            ]
        )
        self.assertEqual(contributors(data).bus_factor, 2)

    def test_emails_match_case_insensitively(self):
        data = repo_data(
            [
                commit("1", "Ada", "Ada@Example.com", "2024-01-01T00:00:00+00:00"),
                commit("2", "Ada L.", "ada@example.com", "2024-01-02T00:00:00+00:00"),
            ]
        )
        report = contributors(data)
        self.assertEqual(len(report.contributors), 1)
        self.assertEqual(report.contributors[0].commits, 2)
        self.assertEqual(report.contributors[0].email, "ada@example.com")

    def test_ties_sort_by_name_for_stable_output(self):
        data = repo_data(
            [
                commit("1", "Zed", "z@x", "2024-01-01T00:00:00+00:00"),
                commit("2", "Amy", "a@x", "2024-01-02T00:00:00+00:00"),
            ]
        )
        self.assertEqual([s.name for s in contributors(data).contributors], ["Amy", "Zed"])

    def test_no_commits_means_no_bus_factor(self):
        report = contributors(repo_data())
        self.assertIsNone(report.bus_factor)
        self.assertEqual(report.contributors, ())

    def test_missing_author_name_is_labelled(self):
        data = repo_data([commit("1", "", "x@x", "2024-01-01T00:00:00+00:00")])
        self.assertEqual(contributors(data).contributors[0].name, "(unknown)")


class HotspotTests(unittest.TestCase):
    def setUp(self):
        self.data = repo_data(
            [
                commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00", ("x.py", 3, 1), ("y.py", 1, 0)),
                commit("2", "A", "a@x", "2024-01-02T00:00:00+00:00", ("x.py", 1, 2)),
                commit("3", "B", "b@x", "2024-01-03T00:00:00+00:00", ("y.py", 50, 0), ("z.py", 1, 1)),
            ]
        )

    def test_ranks_by_change_count(self):
        ranked = hotspots(self.data)
        self.assertEqual([h.path for h in ranked], ["y.py", "x.py", "z.py"])
        self.assertEqual((ranked[1].changes, ranked[1].added, ranked[1].removed), (2, 4, 3))

    def test_ties_break_by_churn_then_path(self):
        data = repo_data(
            [commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00", ("small.py", 1, 0), ("big.py", 9, 9))]
        )
        self.assertEqual([h.path for h in hotspots(data)], ["big.py", "small.py"])

    def test_top_limits_rows(self):
        self.assertEqual(len(hotspots(self.data, top=1)), 1)

    def test_exclude_globs_remove_paths(self):
        self.assertEqual([h.path for h in hotspots(self.data, exclude=["*.py"])], [])
        self.assertEqual([h.path for h in hotspots(self.data, exclude=["y*"])], ["x.py", "z.py"])


class StaleBranchTests(unittest.TestCase):
    NOW = datetime(2024, 4, 1, tzinfo=UTC)

    def test_idle_for_at_least_the_threshold_is_stale(self):
        branches = [
            Branch("exactly", self.NOW - timedelta(days=90)),
            Branch("fresh", self.NOW - timedelta(days=10)),
        ]
        result = stale_branches(repo_data(branches=branches), days=90, now=self.NOW)
        self.assertEqual([b.name for b in result], ["exactly"])
        self.assertEqual(result[0].age_days, 90)

    def test_branch_without_timestamp_is_reported_with_unknown_age(self):
        result = stale_branches(repo_data(branches=[Branch("ghost", None)]), now=self.NOW)
        self.assertEqual(result[0].age_days, None)

    def test_naive_branch_dates_are_accepted(self):
        branches = [Branch("naive", datetime(2023, 1, 1))]
        result = stale_branches(repo_data(branches=branches), days=90, now=self.NOW)
        self.assertEqual(result[0].name, "naive")

    def test_results_sorted_by_name(self):
        branches = [
            Branch("b", datetime(2023, 1, 1, tzinfo=UTC)),
            Branch("a", datetime(2023, 1, 1, tzinfo=UTC)),
        ]
        result = stale_branches(repo_data(branches=branches), days=1, now=self.NOW)
        self.assertEqual([b.name for b in result], ["a", "b"])


class TodoTests(unittest.TestCase):
    def count(self, text):
        return todos(repo_data(contents=[("f.py", text)]))

    def test_counts_each_marker_separately(self):
        item = self.count("TODO a\nFIXME b\nHACK c\nTODO d\n")[0]
        self.assertEqual((item.todo, item.fixme, item.hack, item.total), (2, 1, 1, 4))

    def test_matches_whole_words_only(self):
        self.assertEqual(self.count("TODOS and TODO_LIST and MYHACK"), ())

    def test_lower_case_words_are_not_markers(self):
        self.assertEqual(self.count("todo later, fixme soon"), ())

    def test_files_without_markers_are_omitted(self):
        self.assertEqual(todos(repo_data(contents=[("clean.py", "print(1)")])), ())

    def test_exclude_applies_to_todos(self):
        data = repo_data(contents=[("vendor/x.py", "TODO"), ("src/y.py", "TODO")])
        self.assertEqual([t.path for t in todos(data, exclude=["vendor/*"])], ["src/y.py"])


class LargeFileTests(unittest.TestCase):
    def test_threshold_is_strictly_greater_than(self):
        data = repo_data(tracked=[("exact.bin", 1000), ("over.bin", 1001)])
        self.assertEqual([f.path for f in large_files(data, 1000)], ["over.bin"])

    def test_largest_first(self):
        data = repo_data(tracked=[("a", 5_000), ("b", 9_000)])
        self.assertEqual([f.path for f in large_files(data, 1)], ["b", "a"])

    def test_exclude_applies_to_large_files(self):
        data = repo_data(tracked=[("dist/app.js", 9_000), ("a", 9_000)])
        self.assertEqual([f.path for f in large_files(data, 1, exclude=["dist/*"])], ["a"])


class AnalyzeTests(unittest.TestCase):
    def test_warnings_count_stale_large_and_todo_items(self):
        data = repo_data(
            [commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00", ("x.py", 1, 0))],
            branches=[Branch("old", datetime(2023, 1, 1, tzinfo=UTC))],
            tracked=[("big.bin", 2_000_000)],
            contents=[("x.py", "TODO")],
        )
        result = analyze(data, stale_days=90, now=datetime(2024, 4, 1, tzinfo=UTC))
        self.assertEqual(result.warnings, 3)

    def test_clean_repository_has_no_warnings(self):
        data = repo_data([commit("1", "A", "a@x", "2024-01-01T00:00:00+00:00")])
        self.assertEqual(analyze(data, now=datetime(2024, 1, 2, tzinfo=UTC)).warnings, 0)


if __name__ == "__main__":
    unittest.main()
