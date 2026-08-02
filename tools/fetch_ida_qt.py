"""Download a published ida-qt-libs release and verify it.

Intended to be vendored or called by a consumer's setup.py so a fresh CI runner
needs no local Qt build.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import zipfile

from tools.fetch_source import download, verify

DEFAULT_REPO = "mahmoudimus/ida-qt-libs"


def release_asset_url(repo: str, tag: str, filename: str) -> str:
    return f"https://github.com/{repo}/releases/download/{tag}/{filename}"


def parse_checksums(text: str) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2:
            checksums[parts[1]] = parts[0]
    return checksums


def fetch(tag: str, dest: pathlib.Path, repo: str = DEFAULT_REPO) -> pathlib.Path:
    """Download, verify, and extract *tag*; return the extracted directory."""
    dest.mkdir(parents=True, exist_ok=True)
    filename = f"{tag}.zip"

    sums_path = download(
        release_asset_url(repo, tag, "SHA256SUMS"), dest / "SHA256SUMS"
    )
    checksums = parse_checksums(sums_path.read_text(encoding="utf-8"))
    if filename not in checksums:
        raise KeyError(f"SHA256SUMS has no entry for {filename}")

    archive = download(release_asset_url(repo, tag, filename), dest / filename)
    verify(archive, checksums[filename])

    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(dest)

    return dest / tag


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--dest", type=pathlib.Path, default=pathlib.Path("ida-qt"))
    parser.add_argument("--repo", default=DEFAULT_REPO)
    options = parser.parse_args(argv)

    extracted = fetch(options.tag, options.dest, options.repo)
    print(extracted)
    return 0


if __name__ == "__main__":
    sys.exit(main())
