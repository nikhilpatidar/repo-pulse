# repo-pulse

[![CI](https://github.com/nikhilpatidar/repo-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/nikhilpatidar/repo-pulse/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

repo-pulse is a dependency-free Python CLI that turns local Git history into a compact health report: commit activity, contributor concentration (bus factor), churn hotspots, stale branches, maintenance markers, and large tracked files. It runs entirely offline and never modifies the repository it reads.

## Install

From a clone of this repository:

```bash
python -m pip install .
```

repo-pulse needs only Python 3.10+ and a `git` executable on `PATH`.

## Quick start

```bash
repo-pulse summary --repo .
repo-pulse report --repo . --format markdown
repo-pulse report --repo . --strict --days 180   # fails with exit code 1 when warnings exist
```

## Commands

Every command accepts `--repo`, `--since`, `--top`, `--exclude`, `--large-threshold`, and `--format text|json|markdown`. Run `repo-pulse COMMAND --help` for the full list.

### summary

Headline numbers only: commit volume, active days, first and last commit, bus factor, and the total warning count.

```text
Repository health
Commits: 4
Commits/week: 0.46
Active days: 4
First commit: 2024-01-01
Last commit: 2024-03-02
Bus factor: 2
Warnings: 6
```

### contributors

Commit share per contributor, sorted by commits, with the bus factor.

```text
Repository health
Commits: 4
Commits/week: 0.46
Active days: 4
First commit: 2024-01-01
Last commit: 2024-03-02
Bus factor: 2

Contributors
  Sam <sam@example.com>: 2 (50.0%)
  Alex <alex@example.com>: 1 (25.0%)
  Demo <demo@example.com>: 1 (25.0%)
```

### hotspots

Files that were changed in the most commits. Ties are broken by total lines churned, then by path.

```text
Hotspots
  README.md: 1 change (+2/-0)
  app.py: 1 change (+2/-0)
  data.txt: 1 change (+2/-0)
  large.bin: 1 change (+0/-0)
```

### stale-branches

Local branches whose tip is at least `--days` old (default 90). Branches with no readable date are listed as unknown.

```text
Stale branches
  main: last commit 2024-03-02, 1010 days idle
  stale: last commit 2024-01-01, 1071 days idle
```

### todos

Files containing `TODO`, `FIXME`, or `HACK` as whole, upper-case words.

```text
TODO markers
  README.md: TODO 1, FIXME 0, HACK 0
  app.py: TODO 0, FIXME 1, HACK 0
  data.txt: TODO 0, FIXME 0, HACK 1
```

### report

All sections together. Add `--strict` to exit with code 1 when any warning is present, which makes it suitable for CI gates.

```text
Repository health
Commits: 4
Commits/week: 0.46
Active days: 4
First commit: 2024-01-01
Last commit: 2024-03-02
Bus factor: 2
Warnings: 6

Contributors
  Sam <sam@example.com>: 2 (50.0%)
  Alex <alex@example.com>: 1 (25.0%)
  Demo <demo@example.com>: 1 (25.0%)

Hotspots
  README.md: 1 change (+2/-0)
  app.py: 1 change (+2/-0)
  data.txt: 1 change (+2/-0)
  large.bin: 1 change (+0/-0)

Stale branches
  main: last commit 2024-03-02, 1010 days idle
  stale: last commit 2024-01-01, 1071 days idle

TODO markers
  README.md: TODO 1, FIXME 0, HACK 0
  app.py: TODO 0, FIXME 1, HACK 0
  data.txt: TODO 0, FIXME 0, HACK 1

Large files
  large.bin: 1,100,000 bytes
```

The complete output of every command on the demo repository is in [examples/sample-report.md](examples/sample-report.md). Stale-branch ages depend on the day the command runs.

## Options

| Option | Applies to | Meaning |
|---|---|---|
| `--repo PATH` | all | Repository to analyze. Subdirectories work; analysis always covers the whole work tree. |
| `--since DATE` | all | Count only commits authored on or after `DATE` (`YYYY-MM-DD` or ISO-8601). Naive dates are local time. |
| `--top N` | all | Rows in ranked lists. Must be at least 1. |
| `--exclude GLOB` | all | Ignore matching paths in hotspots, TODO, and large-file sections. Repeatable. |
| `--large-threshold BYTES` | all | Flag tracked files larger than this size. Default `1000000`. |
| `--days N` | `stale-branches`, `report` | Minimum idle days for a branch to count as stale. Default `90`. |
| `--strict` | `report` | Exit with code 1 when any warning is found. |
| `--format` | all | `text` (default), `json`, or `markdown`. |
| `--version` | global | Print the version. |

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Successful analysis |
| 1 | Warnings found by `report --strict` |
| 2 | Usage error, missing Git, or a path that is not a repository |

Expected errors print one line to stderr, for example `repo-pulse: error: not a Git repository: /tmp/notes`.

## JSON schema

`--format json` always returns the complete analysis, so the schema never changes between subcommands. The top-level keys are:

- `activity`: `commit_count`, `commits_per_week`, `active_days`, `first_commit`, `last_commit` (ISO-8601 strings or `null`).
- `contributors`: `bus_factor` (integer or `null`) and `contributors`, a list of `name`, `email`, `commits`, and `share` (0 to 1).
- `hotspots`: list of `path`, `changes`, `added`, `removed`.
- `stale_branches`: list of `name`, `last_commit`, `age_days` (both `null` when the date is unknown).
- `todos`: list of `path`, `todo`, `fixme`, `hack`, `total`.
- `large_files`: list of `path`, `size_bytes`, `threshold_bytes`.
- `warnings`: `len(stale_branches) + len(todos) + len(large_files)`.

## How the metrics work

**Commits per week** divides the commit count by the span from the first to the last commit in the window, with the span floored at one week. A burst of commits in a single day therefore reports the commit count rather than an inflated rate.

**Bus factor** ranks contributors by commits in the window and returns the smallest number of top contributors whose combined commits are strictly greater than half of all commits. An exact 50% split does not count as coverage, so two people with equal shares have a bus factor of 2. Contributors are identified by lower-cased email; commits with no email fall back to the author name. Mailmap-style merging is not applied.

**Hotspots** count the commits that touched each file. Renames are reported as a deletion plus an addition, because rename detection is disabled to keep parsing unambiguous.

**Stale branches** use the committer date of each local branch tip. A branch is stale when that tip is at least `--days` old.

**TODO markers** are whole-word, upper-case matches for `TODO`, `FIXME`, and `HACK` in the checked-out text files. Files containing a NUL byte in their first 8 KB are treated as binary and skipped. Files larger than 5 MB are not read.

**Large files** compare the working-tree size of each tracked regular file with the threshold. The comparison is strict: a file of exactly the threshold size is not flagged.

## Limitations

- Requires a non-bare repository with a work tree. Shallow clones report only the history they contain.
- Only local branches are checked for staleness. Remote-tracking branches still contribute commits to the activity and contributor sections.
- Contributors are not merged across different email addresses unless the address matches exactly, ignoring case.
- Marker detection is textual. A `TODO` inside a string literal or a comment that is not a marker still counts.
- Very large histories are bounded by a 120-second timeout per Git command.
- Paths containing tabs, newlines, or double quotes are quoted by Git in `--numstat` output, so their hotspot entries show the quoted form. Their contents are still scanned for markers.

## Roadmap

- Mailmap support for merging contributor identities
- Remote-tracking branch staleness with a `--remote` option
- Trend windows that compare two periods side by side
- Configurable marker vocabulary

## Development

```bash
make test     # unittest suite; no third-party packages required
make lint     # ruff check and format check (pip install ruff)
make format   # apply ruff formatting and fixable lint rules
make run-demo # build a demo repository in /tmp and run the report
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), the [architecture notes](docs/ARCHITECTURE.md), and the [design decisions](docs/DESIGN.md). Issue templates live in [.github/ISSUE_TEMPLATE](.github/ISSUE_TEMPLATE/).

## License

MIT, copyright nikhilpatidar. See [LICENSE](LICENSE).
