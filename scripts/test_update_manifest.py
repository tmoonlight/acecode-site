import copy
import json
import unittest
from pathlib import Path

from update_manifest import update_manifest
from sync_catalog import CDN


def release(version="1.2.3"):
    names = ["acecode-windows-x64.zip", "acecode-windows-arm64.zip",
             f"ACECode-{version}-macos-x64-update.zip", f"ACECode-{version}-macos-arm64-update.zip",
             f"acecode-{version}-linux-x64-update.zip", f"acecode-{version}-linux-arm64-update.zip",
             f"ACECode-{version}-windows-x64-setup.exe", f"ACECode-{version}-macos-arm64.pkg",
             "acecode-linux-x64.tar.gz", "acecode-linux-deepin-x64.zip", "ace-browser-bridge.zip"]
    return {"version": version, "tag": "v" + version, "published_at": "2026-12-01T00:00:00Z",
            "prerelease": False, "notes": "release notes",
            "packages": [{"file": name, "url": f"{CDN}/v{version}/{name}",
                          "sha256": "c" * 64, "size": 1024} for name in names]}


class UpdaterTest(unittest.TestCase):
    def test_exact_targets_and_versioned_paths_without_changing_downloads(self):
        older = release("1.2.2")
        older["packages"] = older["packages"][:1]
        catalog = {"latest": "1.2.3", "releases": [
            dict(release("1.2.5"), prerelease=True), release("1.2.4-pre.1"), release(), older]}
        before = copy.deepcopy(catalog)
        data = update_manifest(catalog)
        self.assertEqual(catalog, before)
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["latest"], "1.2.3")
        latest, previous = data["releases"]
        self.assertEqual(latest["notes"], "release notes")
        self.assertEqual(latest["published_at"], older["published_at"])
        self.assertEqual({p["target"] for p in latest["packages"]}, {
            "windows-x64", "windows-arm64", "macos-x64", "macos-arm64",
            "linux-x64-updater-v1", "linux-arm64-updater-v1"})
        self.assertEqual(latest["packages"][0], {
            "target": "windows-x64", "file": "v1.2.3/acecode-windows-x64.zip",
            "size": 1024, "sha256": "c" * 64})
        self.assertEqual(previous["packages"][0]["file"], "v1.2.2/acecode-windows-x64.zip")

    def test_bad_metadata_or_missing_targets_stop_publication(self):
        for changes in [{"url": "https://other.test/a.zip"}, {"size": 0}, {"size": True},
                        {"sha256": None}, {"sha256": "x" * 64}, {"file": "../broken.zip"}]:
            item = release()
            item["packages"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                update_manifest({"latest": "1.2.3", "releases": [item]})
        for change in ["duplicate", "missing", "tag", "stale"]:
            item = release()
            if change == "duplicate":
                item["packages"].append(item["packages"][0])
            if change == "missing":
                item["packages"].pop(3)
            if change == "tag":
                item["tag"] = "v1.2.3/.."
            with self.subTest(change=change), self.assertRaises(ValueError):
                update_manifest({"latest": "1.2.2" if change == "stale" else "1.2.3",
                                 "releases": [item, release("1.2.2")]})

    def test_published_snapshot(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / "public/aceupdate.json").read_bytes())
        data = update_manifest(catalog)
        self.assertEqual(data["latest"], catalog["latest"])
        for item in data["releases"]:
            for package in item["packages"]:
                self.assertRegex(package["file"], r"^v[0-9]+\.[0-9]+\.[0-9]+/[A-Za-z0-9.-]+\.zip$")


if __name__ == "__main__":
    unittest.main()
