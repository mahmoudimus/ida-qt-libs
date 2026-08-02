import hashlib
import pathlib
import tarfile

import pytest

from tools.fetch_source import (
    ChecksumError,
    extract,
    fetch_qtbase,
    sha256_file,
    verify,
)


def test_sha256_file_matches_hashlib(tmp_path):
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"ida-qt-libs")
    assert sha256_file(blob) == hashlib.sha256(b"ida-qt-libs").hexdigest()


def test_verify_accepts_matching_checksum(tmp_path):
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"ida-qt-libs")
    verify(blob, hashlib.sha256(b"ida-qt-libs").hexdigest())


def test_verify_rejects_mismatched_checksum(tmp_path):
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"tampered")
    with pytest.raises(ChecksumError, match="sha256 mismatch"):
        verify(blob, "0" * 64)


def test_verify_is_case_insensitive(tmp_path):
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"ida-qt-libs")
    verify(blob, hashlib.sha256(b"ida-qt-libs").hexdigest().upper())


def test_fetch_reuses_cached_archive_without_downloading(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    cached = cache / "qtbase-everywhere-src-6.8.2.tar.xz"
    cached.write_bytes(b"ida-qt-libs")
    digest = hashlib.sha256(b"ida-qt-libs").hexdigest()

    def explode(*_args, **_kwargs):
        raise AssertionError("download must not run when the cache is valid")

    monkeypatch.setattr("tools.fetch_source.download", explode)
    assert fetch_qtbase("6.8.2", digest, cache) == cached


def test_fetch_redownloads_when_cached_archive_is_corrupt(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    cached = cache / "qtbase-everywhere-src-6.8.2.tar.xz"
    cached.write_bytes(b"corrupt")
    digest = hashlib.sha256(b"ida-qt-libs").hexdigest()

    def fake_download(url, dest):
        dest.write_bytes(b"ida-qt-libs")
        return dest

    monkeypatch.setattr("tools.fetch_source.download", fake_download)
    assert fetch_qtbase("6.8.2", digest, cache) == cached
    assert cached.read_bytes() == b"ida-qt-libs"


def test_extract_returns_source_root(tmp_path):
    root = tmp_path / "qtbase-everywhere-src-6.8.2"
    root.mkdir()
    (root / "CMakeLists.txt").write_text("project(qtbase)\n")
    archive = tmp_path / "src.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        tar.add(root, arcname=root.name)

    dest = tmp_path / "out"
    extracted = extract(archive, dest)
    assert extracted.name == "qtbase-everywhere-src-6.8.2"
    assert (extracted / "CMakeLists.txt").is_file()
