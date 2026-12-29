"""Security and reliability tests: zip-slip, links, resource limits, atomic cleanup."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest
import zstandard as zstd

from dynacompress.engine import extract_archive
from dynacompress.exceptions import ResourceLimitError, SecurityError
from dynacompress.security import DecompressionGuard, atomic_write_bytes, validate_tar_member


def _make_tar_zst(path: Path, builder) -> None:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        builder(tar)
    cctx = zstd.ZstdCompressor(level=3)
    path.write_bytes(cctx.compress(buf.getvalue()))


def test_validate_tar_member_blocks_traversal_and_absolute(tmp_path: Path) -> None:
    m_rel = tarfile.TarInfo(name="../evil.txt")
    with pytest.raises(SecurityError, match="traversal"):
        validate_tar_member(m_rel, tmp_path)

    m_abs = tarfile.TarInfo(name="/etc/passwd")
    with pytest.raises(SecurityError, match="Absolute"):
        validate_tar_member(m_abs, tmp_path)

    m_win = tarfile.TarInfo(name="C:\\Windows\\System32\\x.dll")
    with pytest.raises(SecurityError, match="Absolute"):
        validate_tar_member(m_win, tmp_path)

    m_sym = tarfile.TarInfo(name="link")
    m_sym.type = tarfile.SYMTYPE
    m_sym.linkname = "/etc/passwd"
    with pytest.raises(SecurityError, match="link"):
        validate_tar_member(m_sym, tmp_path)


def test_extract_archive_rejects_zip_slip(tmp_path: Path) -> None:
    arc = tmp_path / "evil.tar.zst"

    def build(tar: tarfile.TarFile) -> None:
        info = tarfile.TarInfo(name="../../escape.txt")
        data = b"pwned"
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))

    _make_tar_zst(arc, build)
    with pytest.raises(SecurityError):
        extract_archive(arc, tmp_path / "extract")


def test_decompression_guard_limits() -> None:
    guard_size = DecompressionGuard(input_bytes=100, max_output_bytes=500)
    guard_size.check_add(400)
    with pytest.raises(ResourceLimitError, match="max_output_bytes"):
        guard_size.check_add(200)

    guard_ratio = DecompressionGuard(
        input_bytes=100,
        max_output_bytes=10_000_000,
        max_ratio=10.0,
        min_bytes_for_ratio=500,
    )
    with pytest.raises(ResourceLimitError, match="ratio"):
        guard_ratio.check_add(2000)


def test_atomic_write_cleans_up_on_error(tmp_path: Path) -> None:
    target = tmp_path / "out.bin"
    with pytest.raises(RuntimeError, match="boom"), atomic_write_bytes(target) as fp:
        fp.write(b"partial")
        raise RuntimeError("boom")

    assert not target.exists()
    assert list(tmp_path.glob("*.dfc.tmp")) == []
