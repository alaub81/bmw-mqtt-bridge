#!/usr/bin/env bash
# Resolve a single-platform OCI layout to its verified manifest digest.
set -euo pipefail

if [[ $# -ne 2 || ( "$2" != amd64 && "$2" != arm64 ) ]]; then
  echo "Usage: $0 OCI_LAYOUT amd64|arm64" >&2
  exit 2
fi
layout=$1
arch=$2
digest=$(jq -er --arg arch "$arch" '
  select(.schemaVersion == 2 and (.manifests | length) == 1) | .manifests[0] |
  select(.mediaType == "application/vnd.oci.image.manifest.v1+json" and
         .platform.os == "linux" and .platform.architecture == $arch) |
  .digest | select(test("^sha256:[0-9a-f]{64}$"))
' "$layout/index.json")
blob="$layout/blobs/sha256/${digest#sha256:}"
checksum=$(shasum -a 256 <"$blob")
if [[ "sha256:${checksum%% *}" != "$digest" ]]; then
  echo "OCI platform manifest does not match $digest" >&2
  exit 1
fi
printf '%s\n' "$digest"
