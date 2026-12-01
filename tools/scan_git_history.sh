#!/usr/bin/env bash
# Scan trusted checkout objects with redacted output. Unknown ranges scan all refs.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
sha='^[a-f0-9]{40}$'
arguments=(--log-opts=--all)
if [[ $# -eq 2 && "$1" =~ $sha && "$2" =~ $sha ]] &&
  git merge-base --is-ancestor "$1" "$2" 2>/dev/null; then
  arguments=("--log-opts=$1..$2")
fi
python3 tests/install_lint_tools.py gitleaks
exec "$root/.lint-tools/bin/gitleaks" git --redact=100 --no-banner "${arguments[@]}" .
