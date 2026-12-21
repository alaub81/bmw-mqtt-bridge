#!/usr/bin/env python3
"""Complete Renovate's URL-only native lint updates using trusted base metadata."""

import argparse
import base64
import copy
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.request import urlopen


def sha256(url):
    """Hash the actual release download, without extracting or executing it."""
    for attempt in range(2):
        try:
            with urlopen(url, timeout=60) as response:
                digest = hashlib.sha256()
                while chunk := response.read(1024 * 1024):
                    digest.update(chunk)
                return digest.hexdigest()
        except HTTPError as error:
            if attempt or error.code != 618:
                raise
            url += f"?bmb_retry={time.time_ns()}"
    raise ValueError("Download failed")


def complete_update(original, proposed, hash_url=None):
    """Accept only release-tag changes in URLs already approved on the base branch."""
    hash_url = hash_url or sha256
    expected = copy.deepcopy(original)
    changes = []
    for name, old in original.items():
        key = "releaseBase" if "releaseBase" in old else "url"
        new_url = proposed.get(name, {}).get(key)
        if new_url == old[key]:
            continue
        pattern = re.escape(old[key]).replace(re.escape(old["version"]), r"(\d+\.\d+\.\d+)")
        match = re.fullmatch(pattern, new_url or "")
        if not match:
            raise ValueError(f"{name}: only a stable version in the existing URL may change")
        expected[name][key] = new_url
        changes.append((name, key, match[1]))
    if expected != proposed:
        raise ValueError("Native tool PR must change only existing release URLs")

    updated = copy.deepcopy(proposed)
    for name, key, version in changes:
        old = original[name]
        new = updated[name]
        new["version"] = version
        if key == "releaseBase":
            for target, (filename, _) in old["assets"].items():
                filename = filename.replace(old["version"], version)
                new["assets"][target] = [filename, hash_url(new[key] + filename)]
        else:
            new["sha256"] = hash_url(new[key])
    return updated


def already_completed(original, proposed):
    """Recognize a no-write result; CI independently verifies the supplied digests."""
    expected = copy.deepcopy(original)
    for name, old in original.items():
        new = proposed.get(name, {})
        version = new.get("version", "")
        if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
            return False
        key = "releaseBase" if "releaseBase" in old else "url"
        expected[name]["version"] = version
        expected[name][key] = old[key].replace(old["version"], version)
        if "assets" in old:
            for target, (filename, _) in old["assets"].items():
                asset = new.get("assets", {}).get(target, [])
                if not isinstance(asset, list) or len(asset) != 2:
                    return False
                digest = asset[1]
                if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    return False
                expected[name]["assets"][target] = [filename.replace(old["version"], version), digest]
        else:
            digest = new.get("sha256", "")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                return False
            expected[name]["sha256"] = digest
    return expected == proposed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, default=Path("lint-tools.json"))
    parser.add_argument("--github-file", type=Path, required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    envelope = json.loads(args.github_file.read_text())
    proposed = json.loads(base64.b64decode(envelope["content"], validate=False))
    original = json.loads(args.original.read_text())
    if already_completed(original, proposed):
        return
    updated = complete_update(original, proposed)
    if updated == proposed:
        return
    content = json.dumps(updated, indent=2) + "\n"
    args.output.write_text(json.dumps({
        "message": "fix(deps): synchronize native lint versions and checksums",
        "content": base64.b64encode(content.encode()).decode(),
        "sha": envelope["sha"],
        "branch": args.branch,
    }) + "\n")


if __name__ == "__main__":
    main()
