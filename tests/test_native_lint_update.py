"""Native dependency updates must stay complete and within trusted download URLs."""

import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tools import update_native_lint as updater

ROOT = Path(__file__).resolve().parents[1]


class NativeLintUpdateTests(unittest.TestCase):
    def setUp(self):
        # Renovate may leave the live manifest with URL-only edits until completion.
        # Keep the updater's trusted baseline consistent throughout that interval.
        self.original = json.loads((ROOT / "tests/fixtures/native-lint-tools.json").read_text())
        self.proposed = copy.deepcopy(self.original)
        major, minor, patch_version = self.original["hadolint"]["version"].split(".")
        self.next_hadolint = f"{major}.{minor}.{int(patch_version) + 1}"

    def bump(self, name, version=None):
        spec = self.proposed[name]
        if version is None:
            major, minor, patch_version = spec["version"].split(".")
            version = f"{major}.{minor}.{int(patch_version) + 1}"
        key = "releaseBase" if "releaseBase" in spec else "url"
        spec[key] = spec[key].replace(spec["version"], version)
        return version

    def test_every_native_tool_updates_version_filenames_and_each_platform_digest(self):
        for name in self.original:
            with self.subTest(tool=name):
                self.proposed = copy.deepcopy(self.original)
                version = self.bump(name)
                downloads = []

                def hash_url(url):
                    downloads.append(url)
                    return f"{len(downloads):064x}"

                result = updater.complete_update(self.original, self.proposed, hash_url)
                new = result.pop(name)
                untouched = copy.deepcopy(self.original)
                old = untouched.pop(name)
                self.assertEqual(result, untouched)
                self.assertEqual(new["version"], version)
                if "assets" in old:
                    self.assertEqual(len(downloads), len(old["assets"]))
                    for index, (target, (filename, _)) in enumerate(old["assets"].items(), 1):
                        expected_name = filename.replace(old["version"], version)
                        self.assertEqual(new["assets"][target], [expected_name, f"{index:064x}"])
                        self.assertIn(new["releaseBase"] + expected_name, downloads)
                else:
                    self.assertEqual(downloads, [new["url"]])
                    self.assertEqual(new["sha256"], f"{1:064x}")

    def test_rejects_untrusted_changes_before_any_download(self):
        cases = [
            lambda spec: spec["hadolint"].update(releaseBase="https://evil.invalid/2.16.1/"),
            lambda spec: spec["hadolint"].update(version=self.next_hadolint),
            lambda spec: spec["hadolint"]["assets"].update({"linux-x86_64": ["../../file", "0" * 64]}),
            lambda spec: spec["cppcheck"].update(
                url=spec["cppcheck"]["url"].replace(spec["cppcheck"]["version"], "../../bad")),
            lambda spec: spec.update(extra={"url": "https://evil.invalid/"}),
            lambda spec: spec.pop("shellcheck"),
        ]
        for change in cases:
            proposed = copy.deepcopy(self.original)
            change(proposed)
            with self.subTest(change=proposed), patch.object(updater, "sha256") as download:
                with self.assertRaises(ValueError):
                    updater.complete_update(self.original, proposed, download)
                download.assert_not_called()

    def test_failed_platform_download_produces_no_commit_payload(self):
        self.bump("hadolint", self.next_hadolint)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / "original.json"
            envelope = root / "file.json"
            output = root / "commit.json"
            original.write_text(json.dumps(self.original))
            envelope.write_text(json.dumps({
                "content": base64.b64encode(json.dumps(self.proposed).encode()).decode(), "sha": "blob",
            }))
            with patch("sys.argv", ["update", "--original", str(original), "--github-file", str(envelope),
                                    "--output", str(output), "--branch", "renovate/hadolint"]), \
                    patch.object(updater, "sha256", side_effect=["f" * 64, OSError("Download failed")]) as download:
                with self.assertRaises(OSError):
                    updater.main()
                self.assertEqual(download.call_count, 2)
            self.assertFalse(output.exists())

    def test_hashes_actual_download_and_retries_expired_github_redirect(self):
        payload = b"official release binary"
        url = "https://github.com/hadolint/hadolint/releases/download/v2.16.1/hadolint-linux-arm64"
        with patch.object(updater, "urlopen", side_effect=[
            HTTPError(url, 618, "jwt:expired", None, None), io.BytesIO(payload),
        ]) as download:
            self.assertEqual(updater.sha256(url), hashlib.sha256(payload).hexdigest())
            self.assertEqual(download.call_count, 2)
            self.assertTrue(download.call_args.args[0].startswith(url + "?bmb_retry="))

    def test_cli_writes_complete_manifest_with_original_blob_lease(self):
        self.bump("hadolint", self.next_hadolint)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, envelope, output = (root / name for name in ("original.json", "file.json", "commit.json"))
            original.write_text(json.dumps(self.original))
            envelope.write_text(json.dumps({
                "content": base64.b64encode(json.dumps(self.proposed).encode()).decode(), "sha": "original-blob",
            }))
            with patch("sys.argv", ["update", "--original", str(original), "--github-file", str(envelope),
                                    "--output", str(output), "--branch", "renovate/hadolint"]), \
                    patch.object(updater, "sha256", return_value="f" * 64):
                updater.main()
            body = json.loads(output.read_text())
            manifest = json.loads(base64.b64decode(body["content"]))
            self.assertEqual(body["sha"], "original-blob")
            self.assertEqual(body["branch"], "renovate/hadolint")
            self.assertEqual(manifest["hadolint"]["version"], self.next_hadolint)
            self.assertTrue(all(asset[1] == "f" * 64 for asset in manifest["hadolint"]["assets"].values()))

    def test_unchanged_manifest_needs_no_download(self):
        with patch.object(updater, "sha256") as download:
            self.assertEqual(updater.complete_update(self.original, self.original, download), self.original)
        download.assert_not_called()

    def test_completed_manifest_after_base_merge_needs_no_download_or_commit(self):
        self.bump("shellcheck")
        completed = updater.complete_update(self.original, self.proposed, lambda url: "f" * 64)
        # A maintainer can merge a newer base into an already completed tool PR.
        for name in ("hadolint", "cppcheck"):
            self.proposed = copy.deepcopy(completed)
            self.bump(name)
            completed = updater.complete_update(completed, self.proposed, lambda url: "e" * 64)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original, envelope, output = (root / name for name in ("original.json", "file.json", "commit.json"))
            original.write_text(json.dumps(self.original))
            envelope.write_text(json.dumps({
                "content": base64.b64encode(json.dumps(completed).encode()).decode(), "sha": "completed-blob",
            }))
            with patch("sys.argv", ["update", "--original", str(original), "--github-file", str(envelope),
                                    "--output", str(output), "--branch", "renovate/completed"]), \
                    patch.object(updater, "sha256") as download:
                updater.main()
            download.assert_not_called()
            self.assertFalse(output.exists())

    def test_incomplete_or_untrusted_metadata_is_not_treated_as_completed(self):
        self.bump("shellcheck")
        self.assertFalse(updater.already_completed(self.original, self.proposed))
        completed = updater.complete_update(self.original, self.proposed, lambda url: "f" * 64)
        for mutation in (
            lambda spec: spec["shellcheck"].update(releaseBase="https://evil.invalid/v0.11.1/"),
            lambda spec: spec["shellcheck"]["assets"].pop("linux-arm64"),
            lambda spec: spec["cppcheck"].update(sha256="invalid"),
            lambda spec: spec["hadolint"].update(versionFlag="untrusted"),
        ):
            proposed = copy.deepcopy(completed)
            mutation(proposed)
            self.assertFalse(updater.already_completed(self.original, proposed))


if __name__ == "__main__":
    unittest.main()
