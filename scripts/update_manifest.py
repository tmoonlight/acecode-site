"""Build the schema-1 self-update feed from the complete browser catalog."""
import json
import re

from sync_catalog import CDN


def update_files(version):
    files = {}
    for arch in ("x64", "arm64"):
        files[f"acecode-windows-{arch}.zip"] = f"windows-{arch}"
        files[f"ACECode-{version}-macos-{arch}-update.zip"] = f"macos-{arch}"
        files[f"acecode-{version}-linux-{arch}-update.zip"] = f"linux-{arch}-updater-v1"
    return files


def update_manifest(catalog):
    releases = []
    seen = set()
    for release in catalog["releases"]:
        version = release["version"]
        if release["prerelease"] or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            continue
        tag = f"v{version}"
        if release["tag"] != tag or version in seen:
            raise ValueError(f"Invalid or duplicate release tag for {version}")
        seen.add(version)
        allowed = update_files(version)
        packages = []
        targets = set()
        for asset in release["packages"]:
            name = asset["file"]
            target = allowed.get(name)
            if target is None:
                continue
            path = f"{tag}/{name}"
            if target in targets or asset["url"] != f"{CDN}/{path}":
                raise ValueError(f"Duplicate or unexpected update asset for {tag}: {name}")
            size = asset.get("size")
            digest = asset.get("sha256")
            if type(size) is not int or size <= 0 or not re.fullmatch(r"[a-f0-9]{64}", digest or ""):
                raise ValueError(f"Invalid update size or SHA-256 for {path}")
            packages.append({"target": target, "file": path, "size": size, "sha256": digest})
            targets.add(target)
        if version == catalog["latest"] and targets != set(allowed.values()):
            raise ValueError(f"Incomplete updater release {tag}: {sorted(set(allowed.values()) - targets)}")
        if packages:
            releases.append({"version": version, "published_at": release["published_at"],
                             "notes": release["notes"], "packages": packages})

    # The client selects the highest compatible version independently of latest.
    if not releases or catalog["latest"] != max(
            (r["version"] for r in releases), key=lambda v: tuple(map(int, v.split(".")))):
        raise ValueError("Latest stable version does not match the update packages")
    return {"schema_version": 1, "latest": catalog["latest"], "releases": releases}


def update_bytes(catalog):
    return (json.dumps(update_manifest(catalog), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
