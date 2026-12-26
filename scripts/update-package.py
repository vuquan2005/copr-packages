#!/usr/bin/env python3
"""Update an RPM spec to the latest stable upstream release."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

import rpm


UPSTREAM = {
    "keyd": "rvaiya/keyd",
    "scrcpy": "Genymobile/scrcpy",
    "starship": "starship/starship",
    "yazi": "sxyazi/yazi",
    "resvg": "linebender/resvg",
}
UPSTREAM_CHANGELOGS = {
    "keyd": "docs/CHANGELOG.md",
    "resvg": "CHANGELOG.md",
    "yazi": "CHANGELOG.md",
}
PACKAGES_DIR = Path(__file__).resolve().parents[1] / "packages"
CHECKSUM = re.compile(
    r'^(echo ")([0-9a-f]{64})(\s+%\{SOURCE(\d+)\}"\s*\|\s*sha256sum -c -)$',
    re.MULTILINE,
)


def download(url):
    return urlopen(Request(url, headers={"User-Agent": "copr-packages-updater/1.0"}), timeout=60)


def latest_release(package):
    notes = ""
    if package == "resvg":
        # The spec uses the crate, so check which version is published on crates.io.
        with download(f"https://crates.io/api/v1/crates/{package}") as response:
            version = json.load(response)["crate"]["max_stable_version"]
    else:
        release = json.loads(subprocess.check_output(
            ["gh", "api", f"repos/{UPSTREAM[package]}/releases/latest"], text=True
        ))
        tag = release["tag_name"]
        if release["draft"] or release["prerelease"] or not tag.startswith("v"):
            raise ValueError(f"Unexpected release tag for {package}: {tag}")
        version = tag[1:]
        notes = (release.get("body") or "").strip()

    if not isinstance(version, str) or not re.fullmatch(r"\d+(?:\.\d+)+", version):
        raise ValueError(f"Unsupported stable version for {package}: {version!r}")
    return version, notes


def changelog_section(changelog, version):
    heading = re.search(
        rf"^(#{{1,6}})[ \t]+\[?v?{re.escape(version)}\]?(?:[ \t]+.*)?$",
        changelog,
        re.MULTILINE,
    )
    if not heading:
        return ""

    section = changelog[heading.end():]
    next_heading = re.search(rf"^#{{1,{len(heading[1])}}}[ \t]+", section, re.MULTILINE)
    if next_heading:
        section = section[:next_heading.start()]
    section = section.strip()

    # Yazi defines its issue and PR links at the end of the changelog.
    references = set(re.findall(r"\[(#\d+)\]", section))
    definitions = [
        match[0] for match in re.finditer(r"^\[(#\d+)\]:[^\n]+", changelog, re.MULTILINE)
        if match[1] in references and match[0] not in section
    ]
    if definitions:
        section += "\n\n" + "\n".join(definitions)
    return section


def write_pr_body(path, package, version, notes):
    repository = UPSTREAM[package]
    tag = f"v{version}"
    source = f"https://github.com/{repository}/releases/tag/{tag}"
    changelog_path = UPSTREAM_CHANGELOGS.get(package)
    if changelog_path:
        changelog_url = f"https://raw.githubusercontent.com/{repository}/{tag}/{changelog_path}"
        try:
            with download(changelog_url) as response:
                changelog = response.read().decode("utf-8").replace("\r\n", "\n")
            section = changelog_section(changelog, version)
        except (OSError, HTTPException, UnicodeError) as error:
            print(f"{package}: could not read the upstream changelog: {error}")
        else:
            if section:
                notes = section
                source = f"https://github.com/{repository}/blob/{tag}/{changelog_path}"

    if not notes:
        notes = "Release notes are unavailable. See the upstream release for details."
    elif len(notes.encode("utf-8")) > 60_000:
        notes = notes.encode("utf-8")[:60_000].decode("utf-8", errors="ignore")
        notes += "\n\nRelease notes truncated. See the upstream source for the full text."

    path.write_text(
        "Updates the upstream version, resets the RPM release, refreshes source SHA256 "
        "checksums, and adds a changelog entry. Merging this PR requests a COPR build.\n\n"
        f"## Upstream release notes for {tag}\n\n[Upstream source]({source})\n\n{notes}\n",
        encoding="utf-8",
    )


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
        return False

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
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", choices=UPSTREAM)
    parser.add_argument("--pr-body", type=Path, help="Write Markdown for a new update PR")
    args = parser.parse_args()
    version, notes = latest_release(args.package)
    updated = update_spec(PACKAGES_DIR / f"{args.package}.spec", version)
    if updated and args.pr_body is not None:
        write_pr_body(args.pr_body, args.package, version, notes)


if __name__ == "__main__":
    main()
