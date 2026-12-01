#!/usr/bin/env bash
# Assemble a verified multi-platform index from the two checked release archives.
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: $0 ARTIFACT_DIR REPOSITORY vMAJOR.MINOR.PATCH CANDIDATE_TAG" >&2
  exit 2
fi
artifacts=$1
repository=$2
tag=$3
candidate=$4
tag_pattern='^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'
[[ "$tag" =~ $tag_pattern && "$candidate" =~ ^checked-[a-z0-9.-]+$ ]]
version=${tag#v}
major=${version%%.*}
minor_line=${version%.*}

tools_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
declare -a sources digests
for arch in amd64 arm64; do
  platform_dir="$artifacts/$arch"
  digest=$(<"$platform_dir/checked-digest")
  [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
  if [[ -f "$platform_dir/image.tar" ]]; then
    mkdir -- "$platform_dir/layout"
    tar -xf "$platform_dir/image.tar" -C "$platform_dir/layout"
    test "$("$tools_dir/oci_platform_digest.sh" "$platform_dir/layout" "$arch")" = "$digest"
    # Require an exact copy even if the registry supports rewriting media types.
    skopeo copy --preserve-digests "oci:$platform_dir/layout" "docker://$repository@$digest"
  fi
  digests+=("$digest")
  sources+=("$repository@$digest")
done

metadata="$artifacts/published.json"
docker buildx imagetools create --metadata-file "$metadata" --tag "$repository:$candidate" "${sources[@]}"
index_digest=$(jq -er '."containerimage.descriptor".digest | select(test("^sha256:[0-9a-f]{64}$"))' "$metadata")
index_reference="$repository@$index_digest"
docker buildx imagetools inspect --raw "$index_reference" |
  jq -e --arg amd64 "${digests[0]}" --arg arm64 "${digests[1]}" '
    (.manifests | length) == 2 and
    ([.manifests[] | {os: .platform.os, arch: .platform.architecture, digest}] | sort_by(.arch)) ==
      [{os: "linux", arch: "amd64", digest: $amd64}, {os: "linux", arch: "arm64", digest: $arm64}]
  ' >/dev/null

# Stable aliases advance independently within each eligible version line.
tags=$(git for-each-ref --sort=-version:refname --format='%(refname:strip=2)' 'refs/tags/v*')
aliases=(--tag "$repository:$version")
major_tag=""
minor_tag=""
latest_tag=""
while IFS= read -r ref; do
  [[ "$ref" =~ $tag_pattern ]] || continue
  [[ -n "$latest_tag" ]] || latest_tag=$ref
  if [[ -z "$major_tag" && "$ref" == "v$major."* ]]; then major_tag=$ref; fi
  if [[ -z "$minor_tag" && "$ref" == "v$minor_line."* ]]; then minor_tag=$ref; fi
done <<<"$tags"
[[ "$major_tag" != "$tag" ]] || aliases+=(--tag "$repository:$major")
[[ "$minor_tag" != "$tag" ]] || aliases+=(--tag "$repository:$minor_line")
is_latest=false
if [[ "$latest_tag" == "$tag" ]]; then
  aliases+=(--tag "$repository:latest")
  is_latest=true
fi

docker buildx imagetools create "${aliases[@]}" "$index_reference"
for (( idx=1; idx<${#aliases[@]}; idx+=2 )); do
  observed=$(docker buildx imagetools inspect "${aliases[$idx]}" --format '{{.Manifest.Digest}}')
  if [[ "$observed" != "$index_digest" ]]; then
    echo "Publication of ${aliases[$idx]} does not match $index_digest" >&2
    exit 1
  fi
done
printf 'image_digest=%s\nis_latest=%s\n' "$index_digest" "$is_latest" >>"$GITHUB_OUTPUT"
