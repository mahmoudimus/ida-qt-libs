import hashlib
import zipfile

import pytest

from tools.fetch_ida_qt import fetch, parse_checksums, release_asset_url
from tools.fetch_source import ChecksumError


def test_release_asset_url_points_at_github_downloads():
    assert release_asset_url(
        "mahmoudimus/ida-qt-libs", "ida-9.4.0-qt-6.8.2-win64", "x.zip"
    ) == (
        "https://github.com/mahmoudimus/ida-qt-libs/releases/download/"
        "ida-9.4.0-qt-6.8.2-win64/x.zip"
    )


def test_parse_checksums_reads_sha256sums_format():
    text = "abc123  one.zip\ndef456  two.zip\n"
    assert parse_checksums(text) == {"one.zip": "abc123", "two.zip": "def456"}


def test_parse_checksums_ignores_blank_lines():
    assert parse_checksums("\nabc123  one.zip\n\n") == {"one.zip": "abc123"}


def _make_release(tmp_path, tag):
    payload = tmp_path / "payload"
    (payload / tag / "lib").mkdir(parents=True)
    (payload / tag / "lib" / "Qt6Core.lib").write_bytes(b"\x00lib\x00")
    archive = tmp_path / f"{tag}.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.write(payload / tag / "lib" / "Qt6Core.lib", f"{tag}/lib/Qt6Core.lib")
    return archive


def test_fetch_extracts_a_verified_release(tmp_path, monkeypatch):
    tag = "ida-9.4.0-qt-6.8.2-win64"
    archive = _make_release(tmp_path, tag)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()

    def fake_download(url, dest):
        if dest.name == "SHA256SUMS":
            dest.write_text(f"{digest}  {tag}.zip\n")
        else:
            dest.write_bytes(archive.read_bytes())
        return dest

    monkeypatch.setattr("tools.fetch_ida_qt.download", fake_download)
    extracted = fetch(tag, tmp_path / "out")
    assert (extracted / "lib" / "Qt6Core.lib").is_file()


def test_fetch_refuses_a_tampered_archive(tmp_path, monkeypatch):
    tag = "ida-9.4.0-qt-6.8.2-win64"
    archive = _make_release(tmp_path, tag)

    def fake_download(url, dest):
        if dest.name == "SHA256SUMS":
            dest.write_text(f"{'0' * 64}  {tag}.zip\n")
        else:
            dest.write_bytes(archive.read_bytes())
        return dest

    monkeypatch.setattr("tools.fetch_ida_qt.download", fake_download)
    with pytest.raises(ChecksumError):
        fetch(tag, tmp_path / "out")
