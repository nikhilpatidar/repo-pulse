# Contributing

Use Python 3.10 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
python -m pip install -e . ruff
make test     # unittest suite
make lint     # ruff check and ruff format --check
make format   # apply formatting and fixable lint rules
```

Architecture rules that reviews enforce:

- Only `src/repo_pulse/git.py` runs Git or reads the working tree.
- `analysis.py` stays pure: no subprocess calls, no file access, no clock reads except through a `now` parameter.
- Behavior changes need unit tests on fixtures and, for Git-facing behavior, a test that builds a real repository with `tests/support.py`.
- Update `CHANGELOG.md` and `docs/DESIGN.md` when a rule changes.

Commit subjects are imperative and focused, for example `Exclude stash refs from history`. Keep unrelated changes out of a pull request.
