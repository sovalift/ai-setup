#!/usr/bin/env bash
# Hash of what ran a review: the repo's files .claude/harness-files names and
# every file of the plugin, for review records.
set -euo pipefail

plugin="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$(git rev-parse --show-toplevel)"
mapfile -t pathspecs < <(grep -vE '^(#|[[:space:]]*$)' .claude/harness-files 2>/dev/null || true)
# Tracked files only: untracked ones differ per clone. The plugin's cache copy has no git.
{
  if ((${#pathspecs[@]})); then git ls-files -cz -- "${pathspecs[@]}" | xargs -0 -r cat; fi
  find "$plugin" -type f -not -path '*/__pycache__/*' -print0 | sort -z | xargs -0 cat
} | sha1sum | cut -c1-12
