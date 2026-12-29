"""Tests for content detection module."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dynacompress.detector import analyze_file, compute_entropy, detect_magic_bytes, sample_stats


def test_detect_magic_signatures() -> None:
    assert detect_magic_bytes(b"\x1f\x8b\x08\x00") == "gzip"
    assert detect_magic_bytes(b"BZh91AY") == "bz2"
    assert detect_magic_bytes(b"\xfd7zXZ\x00\x00") == "xz"
    assert detect_magic_bytes(b"\x28\xb5\x2f\xfd\x00") == "zstd"
    assert detect_magic_bytes(b"\x89PNG\r\n\x1a\n") == "png"
    assert detect_magic_bytes(b"\xff\xd8\xff\xe0") == "jpeg"
    assert detect_magic_bytes(b"RIFF\x00\x00\x00\x00WEBP") == "webp"
    assert detect_magic_bytes(b"\x00\x00\x00\x20ftypisom") == "mp4"
    assert detect_magic_bytes(b"plain text header") is None


def test_entropy_and_empty_file(tmp_path: Path) -> None:
    assert compute_entropy(b"") == 0.0
    assert compute_entropy(b"a" * 1000) == 0.0
    assert compute_entropy(os.urandom(8192)) > 7.5

    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    stats = sample_stats(empty)
    assert stats["entropy"] == 0.0
    assert stats["sample_bytes"] == 0


def test_analyze_text_and_binary(tmp_path: Path) -> None:
    txt = tmp_path / "notes.log"
    txt.write_text("INFO hello world\n" * 200, encoding="utf-8")
    p_txt = analyze_file(txt)
    assert p_txt.likely_text is True
    assert p_txt.likely_structured is True
    assert p_txt.already_compressed is False
    assert p_txt.newline_count == 200

    rnd = tmp_path / "blob.bin"
    rnd.write_bytes(os.urandom(16384))
    p_rnd = analyze_file(rnd)
    assert p_rnd.already_compressed is True
    assert p_rnd.likely_text is False


def test_analyze_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        analyze_file(tmp_path / "missing.txt")
