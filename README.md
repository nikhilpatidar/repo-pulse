# repo-pulse

[![CI](https://github.com/nikhilpatidar/repo-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/nikhilpatidar/repo-pulse/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

repo-pulse is a dependency-free Python CLI that turns local Git history into a compact health report: activity, contributor concentration, churn hotspots, stale branches, maintenance markers, and large tracked files.

## Install

```bash
python -m pip install .
```

## Quick start

```bash
repo-pulse report --repo . --format markdown
repo-pulse summary --since 2024-01-01
```

## Commands

### summary

```text
Repository health
Commits: 4
Commits/week: 0.46
Active days: 4
Bus factor: 2
```

### hotspots

```text
Hotspots
  README.md: 1 changes (+2/-0)
  app.py: 1 changes (+2/-0)
  data.txt: 1 changes (+2/-0)
```

### contributors

```text
Contributors
  Sam <sam@example.com>: 2 (50.0%)
  Alex <alex@example.com>: 1 (25.0%)
  Demo <demo@example.com>: 1 (25.0%)
```

### stale-branches

```text
Stale branches
  main: 1010 days
  stale: 1071 days
```

### todos

```text
TODO markers
  README.md: TODO 1, FIXME 0, HACK 0
  app.py: TODO 0, FIXME 1, HACK 0
  data.txt: TODO 0, FIXME 0, HACK 1
```

### report

```text
Repository health
Commits: 4
Commits/week: 0.46
Active days: 4
Bus factor: 2
```

All commands accept `--repo`, `--since`, `--top`, and `--format text|json|markdown`; stale-branches also accepts `--days`, and report accepts `--strict`.

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Successful analysis |
| 1 | Warnings found by `report --strict` |
| 2 | Usage, missing Git, or repository error |

## JSON schema summary

The JSON object contains `activity`, `contributors`, `hotspots`, `stale_branches`, `todos`, `large_files`, and `warnings`. Activity includes commit count, rate, active days, and ISO timestamps. Collection entries expose stable named fields matching the Python dataclasses.

## Bus factor

Contributors are ranked by commits in the selected window. The bus factor is the fewest top contributors whose cumulative commits exceed 50% of all commits. An exact half does not count as coverage.

## Limitations

The tool analyzes local branches and the checked-out working tree. TODO detection is substring-based, renames follow Git's numstat path presentation, and binary or inaccessible files may be omitted from content checks.

## Roadmap

- Optional author identity normalization
- Configurable marker vocabulary and large-file threshold flags
- More historical trend windows and machine-readable summaries

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and the [issue templates](.github/ISSUE_TEMPLATE/).

## License

MIT, copyright nikhilpatidar. See [LICENSE](LICENSE).
