"""Tests for dataset download manager: resume, duplicate skip, checksum, zip-slip, recovery."""

from __future__ import annotations

import hashlib
import io
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

from dynacompress.exceptions import IntegrityError, SecurityError
from dynacompress.intelligence.downloader import (
    DownloadError,
    download_dataset,
    safe_extract_archive,
)
from dynacompress.intelligence.registry import DatasetEntry


def _make_entry(ds_id: str = "fixture", url: str = "") -> DatasetEntry:
    return DatasetEntry(
        id=ds_id,
        name="Fixture Corpus",
        official_source="https://example.com",
        description="Small test corpus",
        file_categories=["text"],
        license="MIT",
        attribution_requirements="none",
        download_instructions="test",
        download_url=url,
        archive_type="zip",
    )


def _make_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("sub/hello.txt", "hello compression corpus\n" * 40)
    return buf.getvalue()


class _FakeHTTPResponse:
    def __init__(self, body: bytes, status: int) -> None:
        self._buf = io.BytesIO(body)
        self.status = status

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args) -> None:
        return None


def test_download_checksum_resume_and_duplicate_skip(tmp_path: Path, monkeypatch) -> None:
    payload = _make_zip_bytes()
    sha = hashlib.sha256(payload).hexdigest()
    range_seen = {"flag": False}

    def fake_urlopen(req, timeout=60.0):
        if req.full_url.endswith("/fail"):
            raise urllib.error.HTTPError(req.full_url, 500, "Server Error", {}, None)  # type: ignore[arg-type]
        rng = req.get_header("Range")
        if rng and rng.startswith("bytes="):
            start = int(rng.split("=")[1].split("-")[0])
            range_seen["flag"] = True
            return _FakeHTTPResponse(payload[start:], status=206)
        return _FakeHTTPResponse(payload, status=200)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    ds_dir = tmp_path / "datasets"
    url = "https://example.com/fixture.zip"
    entry = _make_entry(url=url)

    # Simulate interrupted partial download.
    part = ds_dir / "raw" / "fixture" / "fixture.zip.part"
    part.parent.mkdir(parents=True)
    part.write_bytes(payload[:10])

    meta = download_dataset(entry, datasets_dir=ds_dir, expected_sha256=sha)
    assert range_seen["flag"] is True
    assert meta.resumed is True
    assert meta.skipped_duplicate is False
    assert meta.extracted_files == 1
    assert meta.archive_sha256 == sha
    assert (ds_dir / "raw" / "fixture" / "files" / "sub" / "hello.txt").is_file()

    # Second call skips duplicate download.
    meta2 = download_dataset(entry, datasets_dir=ds_dir, expected_sha256=sha)
    assert meta2.skipped_duplicate is True

    # Wrong checksum removes archive and raises IntegrityError.
    with pytest.raises(IntegrityError):
        download_dataset(entry, datasets_dir=ds_dir, expected_sha256="0" * 64, force=True)
    assert not (ds_dir / "raw" / "fixture" / "fixture.zip").exists()

    # HTTP 500 error produces DownloadError cleanly.
    fail_entry = _make_entry(ds_id="fail_ds", url="https://example.com/fail")
    with pytest.raises(DownloadError, match="HTTP error"):
        download_dataset(fail_entry, datasets_dir=ds_dir)


def test_safe_extract_blocks_zip_and_tar_traversal(tmp_path: Path) -> None:
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../escape.txt", "nope")
    with pytest.raises(SecurityError, match="traversal"):
        safe_extract_archive(evil_zip, tmp_path / "out_zip")

    evil_tar = tmp_path / "evil.tar.gz"
    with tarfile.open(evil_tar, "w:gz") as tar:
        info = tarfile.TarInfo(name="../escape.txt")
        data = b"nope"
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    with pytest.raises(SecurityError, match="traversal"):
        safe_extract_archive(evil_tar, tmp_path / "out_tar")
