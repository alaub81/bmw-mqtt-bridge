#!/usr/bin/env bash
# Reuse an available, unchanged platform pair from the preceding reachable release.
set -euo pipefail

tag=$1
repository=$2
refresh=$3
sources=$4
commit=$(git rev-parse --verify "refs/tags/$tag^{commit}")
printf 'commit=%s\namd64=\narm64=\n' "$commit" >>"$GITHUB_OUTPUT"

context=resources/bmw-mqtt-bridge
if [[ ! -f "$sources/$context/Dockerfile" ]]; then
  # Historical releases built from the repository root.
  test -f "$sources/Dockerfile"
  context=.
fi
printf 'context=%s\n' "$context" >>"$GITHUB_OUTPUT"
test "$(git -C "$sources" rev-parse HEAD)" = "$commit"
if [[ "$refresh" == true ]]; then
  # Historical refresh is allowed only when the version is already published.
  docker buildx imagetools inspect "$repository:${tag#v}" >/dev/null
  exit 0
fi
if [[ "$context" == . ]]; then
  exit 0
fi

previous=$(python3 - "$tag" <<'PY'
import subprocess
import sys

from tools.create_release_notes import previous_tag

tag = sys.argv[1]
tags = subprocess.check_output(["git", "tag", "--merged", f"refs/tags/{tag}"], text=True)
print(previous_tag(tag, tags.splitlines()) or "")
PY
)
if [[ -z "$previous" ]] ||
   ! git cat-file -e "refs/tags/$previous:$context/Dockerfile" 2>/dev/null; then
  exit 0
fi
if git diff --quiet "refs/tags/$previous" "$commit" -- "$context" .dockerignore; then
  :
else
  status=$?
  if (( status == 1 )); then exit 0; fi
  exit "$status"
fi
if report=$(docker buildx imagetools inspect --raw "$repository:${previous#v}" 2>&1); then
  for arch in amd64 arm64; do
    digest=$(jq -er --arg arch "$arch" '
      [.manifests[] | select(.platform.os == "linux" and .platform.architecture == $arch)] |
      select(length == 1) | .[0].digest | select(test("^sha256:[0-9a-f]{64}$"))
    ' <<< "$report")
    printf '%s=%s\n' "$arch" "$digest" >>"$GITHUB_OUTPUT"
  done
elif [[ "$report" == *"manifest unknown"* || "$report" == *"not found"* ]]; then
  echo "No published image for $previous; building both platforms."
else
  printf '%s\n' "$report" >&2
  exit 1
fi
