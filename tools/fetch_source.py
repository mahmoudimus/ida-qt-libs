"""Fetch and verify the Qt source archive."""

from __future__ import annotations

import hashlib
import pathlib
import shutil
import tarfile
import urllib.request

from tools.matrix import qt_source_url

_CHUNK = 1 << 20


class ChecksumError(Exception):
    """Raised when a downloaded archive does not match its pinned checksum."""


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path: pathlib.Path, expected_sha256: str) -> None:
    actual = sha256_file(path)
    if actual.lower() != expected_sha256.lower():
        raise ChecksumError(
            f"sha256 mismatch for {path.name}: "
            f"expected {expected_sha256.lower()}, got {actual}"
        )


def download(url: str, dest: pathlib.Path) -> pathlib.Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url) as response, open(partial, "wb") as handle:
        shutil.copyfileobj(response, handle, _CHUNK)
    partial.replace(dest)
    return dest


def fetch_qtbase(
    qt_version: str, expected_sha256: str, cache_dir: pathlib.Path
) -> pathlib.Path:
    """Return a checksum-verified qtbase archive, downloading only if needed."""
    url = qt_source_url(qt_version)
    dest = cache_dir / url.rsplit("/", 1)[-1]

    if dest.is_file():
        try:
            verify(dest, expected_sha256)
            return dest
        except ChecksumError:
            dest.unlink()

    download(url, dest)
    verify(dest, expected_sha256)
    return dest


def extract(archive: pathlib.Path, dest_parent: pathlib.Path) -> pathlib.Path:
    """Extract *archive* under *dest_parent* and return the source root."""
    dest_parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:xz") as tar:
        roots = {name.split("/", 1)[0] for name in tar.getnames() if name.strip("/")}
        if len(roots) != 1:
            raise ValueError(f"expected one top-level directory, found {sorted(roots)}")
        root = roots.pop()
        tar.extractall(dest_parent, filter="data")
    return dest_parent / root
