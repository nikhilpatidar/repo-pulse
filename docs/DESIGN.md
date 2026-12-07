# Design decisions

- Git output is parsed with explicit separators and `--numstat`; the subprocess boundary is isolated in `git.py`.
- Dates are interpreted as ISO-8601 values, and `--since` is inclusive. Invalid dates are argparse usage errors.
- Bus factor is the smallest ranked contributor count whose cumulative commits exceed 50%, so an exact 50% is not sufficient.
- Stale branches use local branch refs, include branches with no resolvable timestamp, and compare whole elapsed days.
- TODO markers are case-insensitive substring counts; this intentionally favors predictable reporting over language-aware parsing.
- Large-file warnings use the checked-out working-tree size for tracked paths and a strict greater-than threshold of 1,000,000 bytes.
- Subcommands render a focused report by blanking unrelated sections while retaining one stable JSON schema.
- `report --strict` returns 1 when any warning category is present; other successful commands return 0.
