#!/usr/bin/env bash
set -euo pipefail
repo=${1:-/tmp/repo-pulse-demo}; rm -rf "$repo"; mkdir -p "$repo"; cd "$repo"; git init -q -b main; git config user.name Demo; git config user.email demo@example.com
export GIT_AUTHOR_DATE=2024-01-01T10:00:00+0000 GIT_COMMITTER_DATE=2024-01-01T10:00:00+0000; printf '# Demo\nTODO: document\n' > README.md; git add .; git commit -q -m 'Initial documentation'
export GIT_AUTHOR_NAME=Alex GIT_AUTHOR_EMAIL=alex@example.com GIT_AUTHOR_DATE=2024-02-01T10:00:00+0000 GIT_COMMITTER_DATE=2024-02-01T10:00:00+0000; printf 'print("hello")\n# FIXME: improve\n' > app.py; git add .; git commit -q -m 'Add app'
export GIT_AUTHOR_NAME=Sam GIT_AUTHOR_EMAIL=sam@example.com GIT_AUTHOR_DATE=2024-03-01T10:00:00+0000 GIT_COMMITTER_DATE=2024-03-01T10:00:00+0000; printf 'data\n# HACK: replace\n' > data.txt; git add .; git commit -q -m 'Add data'
dd if=/dev/zero of=large.bin bs=1100000 count=1 status=none; git add large.bin; export GIT_AUTHOR_NAME=Sam GIT_AUTHOR_EMAIL=sam@example.com GIT_AUTHOR_DATE=2024-03-02T10:00:00+0000 GIT_COMMITTER_DATE=2024-03-02T10:00:00+0000; git commit -q -m 'Add release artifact'; git branch stale HEAD~3; git checkout -q main
printf 'Demo repository created at %s\n' "$repo"
