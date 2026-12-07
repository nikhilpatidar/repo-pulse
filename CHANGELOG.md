# Changelog

## 0.2.0 - 2026-12-08

### Fixed

- `--since` with a date such as `2024-01-01` no longer crashes with a comparison TypeError. Naive dates are read as local time.
- A missing `--repo` path reports "repository path does not exist" instead of the misleading "git is not installed".
- Running from a subdirectory reports paths relative to the repository root, so file reads and `git log` paths agree.
- `--top` rejects values below 1 instead of silently slicing lists.
- Python 3.10 dropped every commit and branch date, because Git prints `Z` for UTC and Python 3.10 cannot parse it.
- Symlinks, submodules, and deleted files are no longer read or counted.
- Binary files are never scanned for TODO markers. Files over 5 MB are not read.
- Binary changes are counted as one change with zero lines instead of being dropped.
- Git output is read as UTF-8 under a C locale, so non-ASCII author names survive.
- Stash entries are excluded from commit history.
- Single-commit repositories no longer report 7 commits per week.
- Markdown tables escape `|` in paths and names.
- The test suite no longer depends on the current working directory being a Git repository, or on `PYTHONPATH` being set, so `python -m unittest discover -s tests` works in CI.
- Lint passes with ruff, and the lint job checks formatting.

### Changed

- TODO, FIXME, and HACK are matched as whole, upper-case words. Previously any substring match counted, including `TODOS` and `todo_list`.
- Contributors are grouped by lower-cased email, so one person with different capitalization is counted once.
- `summary` prints the headline only. Other subcommands print only their own section, without empty headings.
- JSON output always contains the complete analysis.
- `--days` is accepted by `report` as well as `stale-branches`.

### Added

- `--exclude GLOB` (repeatable) to ignore paths in hotspots, TODO markers, and large files.
- `--large-threshold BYTES` to change the large-file threshold.
- `--version`.
- First and last commit dates in the headline.
- Test coverage for the Git boundary using real throwaway repositories, rendering, and the CLI.

## 0.1.0 - 2024-01-01

- Initial release with activity, contributor, hotspot, branch, TODO, and large-file analysis.
- Added text, Markdown, and JSON output formats.
- Added unittest coverage, demo repository, packaging, and CI configuration.
