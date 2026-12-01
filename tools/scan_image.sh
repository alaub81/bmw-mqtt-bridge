#!/usr/bin/env bash
# Keep the complete vulnerability scan and derive SARIF and the gate from it.
set -euo pipefail

if [[ $# -ne 3 || ( "$2" != docker && "$2" != oci && "$2" != remote ) ]]; then
  echo "Usage: $0 REPORT_PREFIX docker|remote IMAGE | REPORT_PREFIX oci LAYOUT[@DIGEST]" >&2
  exit 2
fi

report=$1
if [[ "$2" == oci ]]; then
  target=(--input "$3")
else
  target=(--image-src "$2" "$3")
fi

mkdir -p -- "$(dirname -- "$report")"
severities=UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL
trivy image --scanners vuln --ignorefile /dev/null --ignore-unfixed=false \
  --severity "$severities" --exit-code 0 --timeout 10m \
  --format json --output "$report.json" "${target[@]}"

# Trivy can omit Results for images without findings. Reject malformed reports.
jq -e 'type == "object" and (.SchemaVersion | type == "number") and
  (.ArtifactType == "container_image") and ((.Results // []) | type == "array")' \
  "$report.json" >/dev/null

trivy convert --ignorefile /dev/null --severity "$severities" \
  --format sarif --output "$report.sarif" "$report.json"

# Convert has no --ignore-unfixed. Filter a temporary copy for the gate only.
gate_dir=$(mktemp -d "${TMPDIR:-/tmp}/bmb-scan.XXXXXXXX")
trap 'rm -f -- "$gate_dir/gate.json"; rmdir -- "$gate_dir"' EXIT
jq '.Results = ((.Results // []) | map(
  if .Vulnerabilities then .Vulnerabilities |= map(
    select(.Status == "fixed" or ((.Status // "") == "" and (.FixedVersion // "") != ""))
  ) else . end
))' "$report.json" >"$gate_dir/gate.json"
trivy convert --ignorefile /dev/null --scanners vuln --severity HIGH,CRITICAL \
  --format table --exit-code 1 "$gate_dir/gate.json"
