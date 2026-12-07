# Architecture

`cli.py` parses arguments and maps expected exceptions to exit codes. `git.py` is the only module allowed to invoke Git; it returns frozen dataclasses from machine-readable commands. `analysis.py` is a pure transformation layer and can be tested entirely with fixtures. `render.py` converts the result to text, Markdown, or JSON. `models.py` defines the contracts between layers.

The package has no runtime dependencies. Git is required only when analyzing a repository. Tests use `unittest` and create temporary repositories for end-to-end coverage.
