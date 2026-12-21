# Development and verification

Run commands from the repository root. [Back to overview](../README.md).

## Local development

Clone the repository and configure your local `.env`:

```bash
git clone https://github.com/alaub81/bmw-mqtt-bridge.git
cd bmw-mqtt-bridge
cp .env.example .env
chmod 600 .env
```

Set your BMW IDs and MQTT connection settings, then build and authenticate:

```bash
docker compose -f compose.dev.yml build
docker compose -f compose.dev.yml stop bmw-mqtt-bridge
docker compose -f compose.dev.yml run --rm -it bmw-mqtt-bridge ./bmw_flow.sh
docker compose -f compose.dev.yml up -d --build
docker compose -f compose.dev.yml logs -f bmw-mqtt-bridge
```

`compose.dev.yml` inherits the runtime settings, healthcheck and token
mount from `compose.yml` through
[Compose extends](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/).
It builds the local `resources/bmw-mqtt-bridge/Dockerfile` as `bmw-mqtt-bridge:dev` with `pull_policy: build`,
so development uses your working tree regardless of `BMB_VERSION`. Only the
top-level volume declaration is repeated because `extends` does not inherit it.
Always include `-f compose.dev.yml` for development commands, including
`stop`, `down`, `run` and `logs`. Plain `docker compose` uses `compose.yml` for the GHCR deployment.

Both configurations share the same project volume when run from the same
directory. Skip authentication when valid tokens are already present, and run
only one bridge per BMW account/token volume.

After code changes, rebuild and replace the development container:

```bash
docker compose -f compose.dev.yml up -d --build --force-recreate
```

## Lint checks

Run all project lint checks with:

```bash
./tests/linter-check.sh
```

The local lint command never fixes or stages files and
returns a non-zero exit code if any check fails or a required tool is missing.
All checks run even when an earlier check fails; the final summary lists the
results. No BMW account, token files, running MQTT broker or Docker daemon is needed.
Cppcheck uses `--check-level=normal` instead of the exhaustive default in the
pinned version. Progress messages are enabled; if it exceeds 120 seconds, the
C++ check fails and subsequent checks still run. Pressing Ctrl+C exits with
code 130 and a short interruption message instead of a Python traceback.

### Tool installation

Use Python 3.12+, Git, Make and a C++ compiler. Widget regression tests use local Node.js when available, otherwise a temporary
Docker container; pnpm is not required. On
macOS install the Hadolint version pinned in `lint-tools.json` on PATH first
(for example through Homebrew) when no macOS asset is listed. The installer downloads native tools with
pinned versions and verified SHA-256 checksums into the ignored `.lint-tools`
directory. Cppcheck is built from its pinned source archive. It leaves system
packages unchanged. Matching tools already present on PATH may be reused.

```bash
python3 -m venv .lint-venv
.lint-venv/bin/python -m pip install --requirement tests/requirements-lint.txt
.lint-venv/bin/python tests/install_lint_tools.py
./tests/linter-check.sh
```

CI calls the same lint entry point. Python packages are pinned in
`tests/requirements-lint.txt`; native versions and checksums are in `lint-tools.json`.
The lint script automatically adds project-local tool directories to PATH.

### File coverage

Git supplies existing tracked files and non-ignored untracked files. Renamed
files are checked at their current path; deleted files are omitted. New files
are included before staging them. Ignored `.env`, tokens, generated output and
installed dependencies are excluded, so the check does not inspect local secrets.

| Files | Check |
| --- | --- |
| Every project text file, including ignore files, EditorConfig and LICENSE | UTF-8, LF, final newline, merge markers and trailing whitespace |
| Shell scripts | ShellCheck |
| Dockerfiles | Hadolint |
| YAML, including Compose and linter configuration | yamllint |
| GitHub Actions workflows, including embedded shell scripts | actionlint with ShellCheck |
| Python scripts and tests | Ruff |
| C++ source and project headers | Cppcheck, C++17, default configuration |
| JSON configuration and manifests | JSON syntax and duplicate keys |
| `.env.example` | Assignment syntax and duplicate keys; no shell execution |
| Markdown documentation and issue templates | PyMarkdown and local link checks |

The vendored `resources/bmw-mqtt-bridge/src/json.hpp` receives text encoding/newline/merge-marker
checks and is parsed as an include during C++ analysis. Its upstream formatting
and standalone third-party lint diagnostics are preserved. Markdown allows two
trailing spaces for hard line breaks. PNG and JPEG assets receive a matching image-signature check, not text decoding.
Unknown text file types still receive the
common text checks; new programming languages should get a dedicated linter.

### Rules

Rule settings live in `.hadolint.yaml`, `.yamllint.yaml`, `.pymarkdown.yaml`
and `ruff.toml`.
Hadolint permits unpinned Alpine package versions so security updates can follow
the selected distribution; other warnings fail the check. Markdown permits long
lines, embedded HTML, bold labels and flexible table alignment to retain the
existing documentation style. PyMarkdown runs in the existing Python environment
and supports the YAML front matter in GitHub issue templates. HTML, JavaScript
and CSS linters are not installed.

This command performs lint checks, not deployment or token authentication.
Run regression tests with the shared local/CI entrypoint:

```bash
./tests/test-check.sh
```

## CI and container releases

CI always runs lint and redacted secret scanning. The diff plan selects Compose
validation, offline regressions, sanitizers, the two isolated integration tests
and image checks. Documentation changes run lint and Compose validation. Unknown
or unresolvable diffs run all checks. `CI required` validates that each planned job
succeeded and that each unplanned job was skipped. Image checks run on native
Linux amd64 and arm64 runners.
CI image builds bypass cached layers so Alpine package upgrades are checked on
every run, even when the Dockerfile and base image digest have not changed.

After `CI required` passes on the exact commit pushed to `main`, tag that commit
with the next unused stable version:

```bash
git tag v1.2.3
git push origin v1.2.3
```

The release workflow builds platform archives or reuses verified platform
digests from the previous reachable stable release when the image inputs match.
Both platforms run a container check and a fresh vulnerability gate. GHCR
receives the exact checked digests. The complete JSON and SARIF reports are
retained for seven days, including when fixable HIGH or CRITICAL findings fail
the gate. The versioned image uses the tag without `v`. Minor and major aliases
follow the highest eligible release in each version line, and `latest` follows
the highest stable release. Releases and refreshes share a concurrency group.

A successful tag release creates commit-based GitHub Release notes with the
published image digest. Existing releases and drafts are preserved. Preview
the notes locally with Python 3.12 or later:

```bash
python3 tools/create_release_notes.py --tag v1.1.8 --output /tmp/bmb-release-notes.md
```

Repository standard: the weekly refresh must rebuild only the newest stable
version (the highest `vMAJOR.MINOR.PATCH` tag), for both amd64 and arm64. Older
versions and prereleases must not be included in the scheduled refresh.
The selected version must already have a published versioned image. The refresh
uses a fresh base image and package installation. To refresh one existing tag, dispatch the release
workflow from `main` with `refresh_tag` set to that tag. Refreshes retain the
historical Dockerfile layout where applicable and do not create release notes.
The security workflow scans the published `latest` platform digests and Git
history separately. The history scan ignores one exact historical finding
for a transient MariaDB test container in an old MediaWiki CI template.
No BMW credentials are needed for these jobs.

Renovate owns regular dependency updates. Dependabot alerts and security updates
are configured separately in GitHub. Native lint tool updates require Dashboard approval to open a PR.
Renovate changes the release URL in `lint-tools.json`; the `native-lint-update`
workflow runs after the PR's CI completes (including failed runs) and completes the matching version, platform artifact names and SHA-256
checksums automatically, including Cppcheck's source archive. It hashes each
download without extracting or executing it and commits only after every download
succeeds. It then dispatches CI on the completed branch because commits made with
`GITHUB_TOKEN` do not trigger push or pull request workflows.
The workflow accepts only same-repository Renovate PRs changing solely
`lint-tools.json`, validates that only stable versions in approved URLs changed,
and executes only the updater from the trusted default-branch revision. It uses
`workflow_run`, without requiring the restricted `pull_request_target` event or
executing PR code or downloading CI artifacts. The current open PR, bot author,
head repository, branch and commit must match before any update. Manifest
validation uses the merge base so independent tool PRs can be merged in any order.
URL, platform
or repository layout changes require manual review. Wait for CI on the completed
commit before merging. The workflow must be merged into the default branch before
it can complete future Renovate PRs. Mend-hosted Renovate does not permit arbitrary
repository scripts through `postUpgradeTasks`, so no self-hosted runner or extra
token is required for this workflow. The
project has no Supercronic dependency.

PR runs emitted by the completion bot are ignored by the updater to prevent
processing its own completed manifests again. Depending on GitHub's Actions
policy, those additional PR runs can require maintainer approval; the explicitly
dispatched CI run validates the completed commit independently.
Already completed manifests also need no further downloads or commits after a
maintainer merges a newer base into the PR. URL-only updates still follow the
strict validation and download path; CI verifies completed download digests.

Updater regression tests use the fixed baseline in
`tests/fixtures/native-lint-tools.json`, independently of incomplete URL-only
edits to the live manifest.

## Pre-deployment tests

Run both checks before building and starting a local development container:

```bash
./tests/linter-check.sh && ./tests/test-check.sh && \
  docker compose -f compose.dev.yml up -d --build --force-recreate
```

`tests/test-check.sh` runs all tests under `tests/` from any working directory. It uses
the project-local `.lint-venv` Python when available, otherwise system Python.
Requirements are Python 3.9+, PyYAML, Bash, Git, jq, OpenSSL, a C++17 compiler available as `c++`, and
Docker CLI with the Compose plugin. Without local Node.js, widget tests require a running Docker daemon and the
`node:24-alpine` image (downloaded automatically on first use). With local Node.js,
no running Docker daemon is required. No BMW account, production tokens or MQTT
broker is required. Missing dependencies, skipped
tests, an empty suite or failed tests return a non-zero exit code.

The separate CI job **Offline regression tests** invokes exactly
`./tests/test-check.sh`. These tests validate token handling and legacy-state rejection,
environment-only configuration, GHCR image selection and shared development settings,
token response validation, permissions, atomic bundle commits and legacy migration, BMW server backoff
and library reconnect suppression, TLS settings,
MQTT status and shutdown handling, background job completion and snapshot generations,
JWT/refresh validation and response limits,
log levels and repeat suppression, Homie deltas/checkpoints/failure retries, heartbeat and
Compose healthcheck logic, and lint file selection/error handling. They use
temporary directories and compiled extracts of the production C++ code with
simulated MQTT functions. They are offline regression tests, not an end-to-end
test of a running container connected to BMW and an actual MQTT broker.

### Sanitizer regression tests

CI runs the same offline suite a second time with AddressSanitizer and
UndefinedBehaviorSanitizer. Run it locally with the same dependencies and a C++
compiler supporting both sanitizers:

```bash
bash tests/sanitizer-check.sh
```

The runner temporarily wraps `c++` to compile every C++ regression fixture with
`-fsanitize=address,undefined`, debug information and frame pointers. Memory errors
and undefined behavior fail the run, including diagnostics from subprocesses whose
non-zero exit is expected by a negative-path test. The wrapper is
removed on exit. The checks exercise compiled production extracts and test
harnesses; Python, prebuilt third-party libraries and the complete running bridge are not
instrumented. Production images keep their ordinary optimized build flags.
These checks complement the separate real MQTT/HTTP integration tests and do not
establish complete code coverage or detect every possible data race.

### Real MQTT integration tests

The separate test image starts Mosquitto on its own loopback interface, exercises
the production Homie publisher with real libmosquitto and removes the broker on
exit. No host ports, BMW credentials or existing MQTT services are used.

```bash
docker build -f tests/Dockerfile.integration -t bmb-mqtt-integration:test .
docker run --rm --network none bmb-mqtt-integration:test
```

CI runs these tests separately from the offline suite. They cover discovery,
retained values, delta suppression, broker restart/replay, crash Last Will and
acknowledged shutdown. The offline suite additionally executes widget expressions
from the actual YAML using Node.js, including opening states, missing Items and
unit conversions. Storage fault injection covers EROFS, ENOSPC, EINTR, failed
flushes and failed renames, checking preservation of old data and temporary-file
cleanup. Separate restart tests interrupt bundle commits before and after rename,
retry interrupted migrations and reject corrupt canonical state. Repeated bursts exercise queue overflow, checkpointing and final state
across two simulated hours; this is not a multi-day soak or a BMW HTTP integration.

### Slow HTTP refresh integration tests

A separate image compiles the production refresh/form/callback code and uses real
libcurl against a loopback HTTP test server. Only the endpoint is replaced;
production HTTP timeouts remain unchanged. No BMW credentials, host ports or
external network are used:

```bash
docker build -f tests/Dockerfile.http -t bmb-http-integration:test .
docker run --rm --network none bmb-http-integration:test
```

The tests cover a slow successful body, a stalled body hitting the 20-second
production timeout, and shutdown before headers or during a partial body. They
check continued background-job polling, single-flight exclusion, unchanged active
credentials, atomic token commits and preservation of existing tokens on failure.
CI runs them separately; the suite takes roughly 25 seconds. These are refresh
worker integration tests, not a complete BMW/MQTT deployment test.
