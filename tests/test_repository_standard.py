"""Regression checks for CI selection and release security boundaries."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools import ci_plan, create_release_notes

ROOT = Path(__file__).resolve().parents[1]


class CIPlanTests(unittest.TestCase):
    def test_documentation_and_test_fixtures_select_their_own_checks(self):
        self.assertEqual(ci_plan.checks_for(["README.md", "openHAB/README.md"]), {"compose"})
        self.assertEqual(ci_plan.checks_for(["tests/Dockerfile.http"]), {"offline", "http"})
        self.assertEqual(
            ci_plan.checks_for(["docs/development.md", "tests/integration_mqtt.py"]),
            {"offline", "compose", "mqtt"},
        )

    def test_shared_build_inputs_and_unknown_diffs_require_full_checks(self):
        for path in ("resources/bmw-mqtt-bridge/src/atomic_file.hpp",
                     ".github/workflows/ci.yml", ".dockerignore", "unexpected"):
            with self.subTest(path=path):
                self.assertEqual(ci_plan.checks_for(["README.md", path]), ci_plan.CHECKS)
        self.assertEqual(ci_plan.plan("", "0" * 40), ci_plan.CHECKS)
        self.assertEqual(ci_plan.plan("0" * 40, "1" * 40), ci_plan.CHECKS)


class ReleaseSelectionTests(unittest.TestCase):
    def test_weekly_refresh_selects_only_the_highest_stable_version(self):
        workflow = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
        script = next(step["run"] for step in workflow["jobs"]["select"]["steps"]
                      if step.get("id") == "tags")
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            output = work / "outputs"
            env = dict(os.environ, GITHUB_EVENT_NAME="schedule", REFRESH_TAG="",
                       GITHUB_OUTPUT=str(output), GIT_AUTHOR_NAME="Test",
                       GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_NAME="Test",
                       GIT_COMMITTER_EMAIL="test@example.invalid")
            git = ["git", "-C", directory]
            subprocess.run(git + ["init", "-q"], env=env, check=True)
            subprocess.run(git + ["commit", "--allow-empty", "-qm", "Fixture"], env=env, check=True)
            cases = [
                ([], []),
                (["v2.0.0-rc.1", "v01.0.0", "unrelated"], []),
                (["v1.10.0", "v1.9.9", "v1.0.0"], ["v1.10.0"]),
            ]
            for tags, expected in cases:
                with self.subTest(tags=tags):
                    for tag in tags:
                        subprocess.run(git + ["tag", tag], env=env, check=True)
                    output.write_text("")
                    result = subprocess.run(["bash", "-euo", "pipefail", "-c", script],
                                            cwd=work, env=env, capture_output=True, text=True, check=False)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    values = dict(line.split("=", 1) for line in output.read_text().splitlines())
                    self.assertEqual(values["refresh"], "true")
                    self.assertEqual(json.loads(values["targets"]), expected)


class ReleaseNotesTests(unittest.TestCase):
    def test_uses_reachable_stable_predecessor_in_numeric_order(self):
        self.assertEqual(
            create_release_notes.previous_tag("v2.0.0", ["v1.9.5", "v1.10.0", "v2.0.0", "v3.0.0-rc"]),
            "v1.10.0",
        )
        self.assertIsNone(create_release_notes.previous_tag("v1.0.0", []))

    def test_includes_direct_commits_and_published_image_without_active_mentions(self):
        digest = "sha256:" + "a" * 64
        text = create_release_notes.render(
            "v1.1.0", "v1.0.0", [("f" * 40, "Improve build @all <em>")], "demo/bmw-mqtt-bridge", digest,
        )
        self.assertIn("Improve build &#64;all &lt;em&gt;", text)
        self.assertIn("compare/v1.0.0...v1.1.0", text)
        self.assertIn("docs/operations.md", text)
        self.assertIn(digest, text)
        with self.assertRaises(ValueError):
            create_release_notes.render("v1.1.0", None, [], "demo/bmw-mqtt-bridge", "invalid")


class TrivyGateTests(unittest.TestCase):
    def test_retains_unfixed_findings_in_both_reports_after_gate_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            trivy = work / "trivy"
            trivy.write_text(r"""#!/usr/bin/env bash
set -eu
case "$1:$*" in
  image:*)
    while [[ "$1" != --output ]]; do shift; done
    cp "$FIXTURE" "$2"
    ;;
  convert:*--format\ sarif*)
    source="${@: -1}"
    while [[ "$1" != --output ]]; do shift; done
    cp "$source" "$2"
    ;;
  convert:*--exit-code\ 1*)
    jq -e '[.Results[].Vulnerabilities[].VulnerabilityID] == ["fixed", "legacy"]' "${@: -1}"
    exit 1
    ;;
  *) exit 2 ;;
esac
""")
            trivy.chmod(0o755)
            fixture = work / "fixture.json"
            vulnerabilities = [
                {"VulnerabilityID": "fixed", "Status": "fixed", "Severity": "HIGH"},
                {"VulnerabilityID": "legacy", "FixedVersion": "1.0", "Severity": "HIGH"},
                {"VulnerabilityID": "unfixed", "Status": "affected", "Severity": "CRITICAL"},
            ]
            report = {"SchemaVersion": 2, "ArtifactType": "container_image",
                      "Results": [{"Vulnerabilities": vulnerabilities}]}
            fixture.write_text(json.dumps(report))
            result = subprocess.run(
                [str(ROOT / "tools/scan_image.sh"), str(work / "scan"), "docker", "image:test"],
                env={**os.environ, "PATH": f"{work}:{os.environ['PATH']}", "FIXTURE": str(fixture)},
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout.strip(), "true")
            for extension in ("json", "sarif"):
                self.assertEqual(json.loads((work / f"scan.{extension}").read_text()), report)


class ReleasePlanTests(unittest.TestCase):
    def test_digest_reuse_requires_same_image_inputs_and_a_published_predecessor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {**os.environ, "PYTHONPATH": str(ROOT)}
            env.update(GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
            git = ["git", "-C", directory]
            subprocess.run(git + ["init", "-q"], check=True, env=env)
            context = root / "resources/bmw-mqtt-bridge"
            context.mkdir(parents=True)
            dockerfile = context / "Dockerfile"
            dockerfile.write_text("FROM scratch\n")
            subprocess.run(git + ["add", "resources"], check=True, env=env)
            subprocess.run(git + ["commit", "-qm", "First image"], check=True, env=env)
            subprocess.run(git + ["tag", "v1.0.0"], check=True, env=env)
            subprocess.run(git + ["commit", "--allow-empty", "-qm", "Docs only"], check=True, env=env)
            subprocess.run(git + ["tag", "v1.1.0"], check=True, env=env)
            amd64 = "sha256:" + "a" * 64
            arm64 = "sha256:" + "b" * 64
            docker = root / "docker"
            docker.write_text('#!/usr/bin/env bash\nif [[ -n ${MISSING:-} ]]; then\n'
                              '  echo "manifest unknown" >&2; exit 1\nfi\nprintf "%s\\n" "$INDEX"\n')
            docker.chmod(0o755)
            results = root / "outputs"
            env.update(
                PATH=f"{root}:{env['PATH']}",
                GITHUB_OUTPUT=str(results),
                INDEX=json.dumps({"manifests": [
                    {"platform": {"os": "linux", "architecture": "amd64"}, "digest": amd64},
                    {"platform": {"os": "linux", "architecture": "arm64"}, "digest": arm64},
                ]}),
            )
            planner = [str(ROOT / "tools/plan_release_image.sh"), "v1.1.0", "registry/image"]
            subprocess.run(planner + ["false", "."], cwd=root, env=env, check=True)
            outputs = dict(line.split("=", 1) for line in results.read_text().splitlines())
            self.assertEqual([outputs["amd64"], outputs["arm64"]], [amd64, arm64])
            subprocess.run(planner + ["false", "."], cwd=root, env={**env, "MISSING": "1"}, check=True)
            outputs = dict(line.split("=", 1) for line in results.read_text().splitlines())
            self.assertEqual([outputs["amd64"], outputs["arm64"]], ["", ""])
            failed_refresh = subprocess.run(planner + ["true", "."], cwd=root, env={**env, "MISSING": "1"},
                                            capture_output=True, check=False)
            self.assertNotEqual(failed_refresh.returncode, 0)
