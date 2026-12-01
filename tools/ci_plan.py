"""Select BMW checks from the Git diff, defaulting to full checks."""

import re
import subprocess
import sys

CHECKS = {"offline", "sanitizers", "image", "mqtt", "http", "compose"}
DOC_SUFFIXES = (".md", ".mediawiki", ".png", ".jpg", ".jpeg")


def checks_for(paths):
    checks = set()
    for path in paths:
        if path in ("README.md", "SECURITY.md", "LICENSE", "todo.md") or (
            path.startswith(("docs/", "openHAB/")) and path.endswith(DOC_SUFFIXES)
        ):
            checks.add("compose")
        elif path in ("ruff.toml", "lint-tools.json", ".pymarkdown.yaml", ".yamllint.yaml",
                      ".hadolint.yaml", ".editorconfig", "tests/requirements-lint.txt",
                      "tests/install_lint_tools.py", "tests/lint.py", "tests/linter-check.sh"):
            checks.add("offline")
        elif path in ("tests/Dockerfile.integration", "tests/integration_mqtt.py", "tests/mqtt_harness.cpp"):
            checks.update(("mqtt", "offline"))
        elif path in ("tests/Dockerfile.http", "tests/integration_http.py"):
            checks.update(("http", "offline"))
        elif path.startswith("openHAB/"):
            checks.add("offline")
        elif path in ("compose.yml", "compose.dev.yml", ".env.example"):
            checks.update(("compose", "offline", "image"))
        else:
            return CHECKS
    return checks or CHECKS


def plan(base, head):
    sha = re.compile(r"[0-9a-f]{40}")
    if not all(sha.fullmatch(ref) for ref in (base, head)):
        return CHECKS
    try:
        subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True, capture_output=True)
        diff = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", base, head])
        return checks_for(diff.decode().strip("\0").split("\0")) if diff else CHECKS
    except (subprocess.CalledProcessError, UnicodeError):
        return CHECKS


if __name__ == "__main__":
    required = plan(*sys.argv[1:])
    for name in sorted(CHECKS):
        print(f"{name}={str(name in required).lower()}")
