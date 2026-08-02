"""Report HexRaysSA/ida-sdk releases that matrix.yaml does not cover yet.

Deliberately does not start a build. A new IDA release needs its Qt version read
off the shipped binary before it can be trusted, so this only files an issue.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.request

from tools.matrix import load_matrix

UPSTREAM_API = "https://api.github.com/repos/HexRaysSA/ida-sdk/releases"


def normalise_tag(tag: str) -> str:
    """Reduce an upstream tag to its bare version, e.g. v9.4.0-release -> 9.4.0."""
    match = re.match(r"v?(\d+(?:\.\d+)*)", tag)
    return match.group(1) if match else tag


def version_key(tag: str) -> tuple[int, ...]:
    """Sortable version tuple, so 9.2 < 9.3 < 9.3.1 < 9.4.0 < 9.10."""
    return tuple(int(part) for part in normalise_tag(tag).split("."))


def unknown_releases(upstream_tags: list[str], known_tags: list[str]) -> list[str]:
    """Upstream releases newer than anything the matrix covers.

    Only *newer* releases are reported. The upstream repo still lists older
    tags (v9.3, v9.2) that this project deliberately does not build, and
    reporting those would file a spurious issue on every scheduled run.
    """
    if not known_tags:
        return list(upstream_tags)

    known = {normalise_tag(tag) for tag in known_tags}
    high_water = max(version_key(tag) for tag in known_tags)
    return [
        tag
        for tag in upstream_tags
        if normalise_tag(tag) not in known and version_key(tag) > high_water
    ]


def fetch_upstream_tags(url: str = UPSTREAM_API) -> list[str]:
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(request) as response:
        payload = json.load(response)
    return [entry["tag_name"] for entry in payload]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--matrix", type=pathlib.Path, default=pathlib.Path("matrix.yaml")
    )
    options = parser.parse_args(argv)

    known = [release.sdk_tag for release in load_matrix(options.matrix)]
    missing = unknown_releases(fetch_upstream_tags(), known)

    if not missing:
        print("matrix.yaml is current")
        return 0

    print("Unsupported upstream releases: " + ", ".join(missing))
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"missing={','.join(missing)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
