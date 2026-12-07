# Design decisions

## Git boundary

- `git.py` is the only module that runs Git. Every command uses explicit separators (`%x1e`, `%x1f`, tab, NUL) or `--numstat`, so author names and paths cannot be confused with delimiters.
- Git runs under `LC_ALL=C` so error messages can be recognized (for example "not a git repository"), with a 120-second timeout per command.
- Paths are always reported relative to the top of the work tree. A reader started in a subdirectory still sees the same paths as `git log`.
- `--no-renames` makes numstat output unambiguous. A rename appears as one deletion and one addition, which slightly favors the new path in hotspots.
- `refs/stash` is excluded. Other refs (local branches, remote-tracking branches, tags) contribute commits, so activity reflects the whole repository rather than the checked-out branch.
- Binary changes are recorded as one change with zero lines, because Git prints `-` for their line counts.

## Working-tree scanning

- Only tracked regular files are considered. Symlinks, submodules, and files deleted from the work tree are skipped.
- Sizes come from `lstat`, so large-file warnings reflect what is on disk now.
- Text is read only for files at most 5 MB. A NUL byte in the first 8 KB marks a file as binary, and binary files are listed for size checks but never scanned for markers.

## Analysis rules

- `--since` is inclusive and filters on the author date inside the analysis layer, so every section agrees. The filter is not passed to Git, which filters on the committer date. Naive dates are interpreted as local midnight.
- Commits per week is `commits / max(span_weeks, 1)`. The one-week floor keeps a burst of commits from producing a misleading rate.
- Bus factor is the smallest rank whose cumulative commits satisfy `covered * 2 > total`. An exact half is not enough.
- Contributors are grouped by lower-cased email, falling back to the lower-cased author name. The displayed name is the most frequent spelling for that identity, and ties sort by name so output is deterministic.
- Hotspots rank by commit count, then by total churn, then by path.
- TODO markers match `\b(TODO|FIXME|HACK)\b` case-sensitively. Lower-case prose and identifiers such as `todo_list` are not markers. This replaces the 0.1.0 substring rule, which counted `TODOS` and similar words.
- Large files use a strict greater-than comparison against `--large-threshold`, default 1,000,000 bytes.
- `--exclude` takes `fnmatch` globs (`*` also matches `/`) and applies to hotspots, TODO markers, and large files. Contributor and branch sections are not filtered, because their identity is not path-based.
- Stale branches are those with `age >= --days`, so a branch exactly at the threshold is stale. Branches with no readable date are always listed, with unknown age.

## Output rules

- `summary` prints the headline only. `contributors`, `hotspots`, `stale-branches`, and `todos` print their own section, and `report` prints everything.
- JSON always contains the full analysis and the full `warnings` count. A stable schema is more useful to scripts than per-command shapes.
- `report --strict` exits with 1 when `warnings > 0`. Other commands never use exit code 1.
- Markdown table cells escape `|` and backslashes, so paths containing pipes do not break tables.

## Error handling

- Expected failures (missing path, non-repository, Git missing, bad flags) print one line to stderr and exit with 2. Unexpected exceptions are not caught, so bugs remain visible.
