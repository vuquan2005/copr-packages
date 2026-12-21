#!/usr/bin/env python3
"""Update an RPM spec to the latest stable upstream release."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import rpm


UPSTREAM = {
    "keyd": "rvaiya/keyd",
    "scrcpy": "Genymobile/scrcpy",
    "starship": "starship/starship",
    "yazi": "sxyazi/yazi",
    "resvg": None,  # Published as a crate rather than a GitHub archive.
}
PACKAGES_DIR = Path(__file__).resolve().parents[1] / "packages"
CHECKSUM = re.compile(
    r'^(echo ")([0-9a-f]{64})(\s+%\{SOURCE(\d+)\}"\s*\|\s*sha256sum -c -)$',
    re.MULTILINE,
)


def download(url):
    return urlopen(Request(url, headers={"User-Agent": "copr-packages-updater/1.0"}), timeout=60)


def latest_version(package):
    repository = UPSTREAM[package]
    if repository:
        release = json.loads(subprocess.check_output(
            ["gh", "api", f"repos/{repository}/releases/latest"], text=True
        ))
        tag = release["tag_name"]
        if release["draft"] or release["prerelease"] or not tag.startswith("v"):
            raise ValueError(f"Unexpected release tag for {package}: {tag}")
        version = tag[1:]
    else:
        with download(f"https://crates.io/api/v1/crates/{package}") as response:
            version = json.load(response)["crate"]["max_stable_version"]

    if not isinstance(version, str) or not re.fullmatch(r"\d+(?:\.\d+)+", version):
        raise ValueError(f"Unsupported stable version for {package}: {version!r}")
    return version


def replace_field(spec, field, value):
    updated, count = re.subn(
        rf"^({field}:[ \t]+)\S+[ \t]*$",
        lambda match: match[1] + value, spec, flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(f"Expected exactly one {field} field, found {count}")
    return updated


def expanded_sources(spec):
    # Let RPM resolve macros such as %{forgesource} and %{version}.
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "package.spec"
        path.write_text(spec)
        expanded = subprocess.check_output(["rpmspec", "-P", str(path)], text=True)

    sources = {}
    for number, url in re.findall(r"^Source(\d*):[ \t]+(\S+)", expanded, re.MULTILINE):
        source = int(number or "0")
        if source in sources or not url.startswith("https://") or "%{" in url:
            raise ValueError(f"Unsupported or duplicate Source{source}: {url}")
        sources[source] = url
    if not sources:
        raise ValueError("No remote RPM sources found")
    return sources


def source_checksum(url):
    digest = hashlib.sha256()
    with download(url) as response:
        for chunk in iter(lambda: response.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def update_spec(path, version):
    original = path.read_text()
    current = re.search(r"^Version:[ \t]+(\S+)", original, re.MULTILINE)[1]
    if rpm.labelCompare(("0", version, "1"), ("0", current, "1")) <= 0:
        print(f"{path.stem}: {current} is already up to date (upstream: {version})")
        return

    updated = replace_field(original, "Version", version)
    updated = replace_field(updated, "Release", "1%{?dist}")
    sources = expanded_sources(updated)
    checksum_sources = [int(match[4]) for match in CHECKSUM.finditer(updated)]
    if sorted(checksum_sources) != sorted(sources):
        raise ValueError(f"Source/checksum mismatch: {list(sources)} vs {checksum_sources}")

    hashes = {number: source_checksum(url) for number, url in sources.items()}
    updated = CHECKSUM.sub(
        lambda match: match[1] + hashes[int(match[4])] + match[3], updated
    )

    date = datetime.now(timezone.utc).strftime("%a %b %d %Y")
    entry = f"* {date} VuQuan - {version}-1\n- Update to upstream {version}.\n"
    updated, count = re.subn(r"^%changelog\n", "%changelog\n" + entry + "\n", updated, flags=re.MULTILINE)
    if count != 1:
        raise ValueError("Expected exactly one %changelog section")

    # Check that the completed spec still parses before replacing the file.
    if expanded_sources(updated) != sources:
        raise ValueError("Source URLs changed while updating checksums")
    path.write_text(updated)
    print(f"{path.stem}: {current} -> {version}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", choices=UPSTREAM)
    args = parser.parse_args()
    update_spec(PACKAGES_DIR / f"{args.package}.spec", latest_version(args.package))


if __name__ == "__main__":
    main()
