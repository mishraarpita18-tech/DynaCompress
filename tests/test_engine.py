"""Integration tests for engine: streaming, parallel frames, archive, NDJSON, verify."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from dynacompress.engine import (
    archive_folder,
    compress_file,
    compress_ndjson,
    decompress_file,
    extract_archive,
    verify_manifest,
)
from dynacompress.exceptions import IntegrityError, OverwriteError
from dynacompress.manifest import load_manifest, manifest_path_for


def test_auto_text_and_binary_roundtrip(tmp_path: Path) -> None:
    txt = tmp_path / "app.log"
    txt.write_text("2026-12-29 INFO ok request_id=abc\n" * 1500, encoding="utf-8")
    man_txt = compress_file(txt, mode="auto")
    assert man_txt.codec == "zstd"
    assert man_txt.out_bytes < man_txt.orig_bytes
    assert verify_manifest(manifest_path_for(man_txt.output)) is True

    restored = decompress_file(man_txt.output, tmp_path / "app.restored.log")
    assert restored.read_bytes() == txt.read_bytes()

    rnd = tmp_path / "random.bin"
    rnd.write_bytes(os.urandom(32_768))
    man_rnd = compress_file(rnd, mode="auto")
    assert man_rnd.codec == "store"
    assert verify_manifest(manifest_path_for(man_rnd.output)) is True


def test_parallel_zstd_frames_roundtrip(tmp_path: Path) -> None:
    src = tmp_path / "large.txt"
    data = ("parallel frame compression payload line 1234567890\n" * 10_000).encode("utf-8")
    src.write_bytes(data)

    man = compress_file(
        src,
        codec="zstd",
        level=3,
        chunk_size=64 * 1024,
        threads=4,
        parallel=True,
    )
    assert man.parallel is True
    assert man.frame_count > 1
    assert verify_manifest(manifest_path_for(man.output)) is True

    restored = decompress_file(man.output, tmp_path / "large.restored.txt")
    assert restored.read_bytes() == data


def test_overwrite_protection_and_tamper_detection(tmp_path: Path) -> None:
    src = tmp_path / "data.txt"
    src.write_text("hello world\n" * 200, encoding="utf-8")
    man = compress_file(src, codec="gzip")

    with pytest.raises(OverwriteError):
        compress_file(src, codec="gzip", overwrite=False)

    # Tamper with artifact bytes; size remains same, SHA-256 or stream fails.
    out_p = Path(man.output)
    raw = bytearray(out_p.read_bytes())
    raw[-1] ^= 0xFF
    out_p.write_bytes(bytes(raw))

    with pytest.raises((IntegrityError, Exception)):
        verify_manifest(manifest_path_for(out_p))

    loaded = load_manifest(manifest_path_for(out_p))
    assert loaded.codec == "gzip"


def test_archive_and_safe_extract_roundtrip(tmp_path: Path) -> None:
    src_dir = tmp_path / "bundle"
    (src_dir / "sub").mkdir(parents=True)
    (src_dir / "a.txt").write_text("alpha\n" * 50, encoding="utf-8")
    (src_dir / "sub" / "b.json").write_text(json.dumps({"k": "v" * 40}), encoding="utf-8")

    arc = tmp_path / "bundle.tar.zst"
    man = archive_folder(src_dir, arc, codec="zstd", level=5)
    assert verify_manifest(manifest_path_for(man.output)) is True

    dest = tmp_path / "out"
    extracted = extract_archive(arc, dest)
    assert len(extracted) == 2
    assert (dest / "bundle" / "a.txt").read_bytes() == (src_dir / "a.txt").read_bytes()
    assert (dest / "bundle" / "sub" / "b.json").read_bytes() == (
        src_dir / "sub" / "b.json"
    ).read_bytes()


def test_ndjson_frame_aware_roundtrip(tmp_path: Path) -> None:
    src = tmp_path / "events.ndjson"
    lines = [json.dumps({"i": i, "event": "click", "val": i * 2}) + "\n" for i in range(250)]
    src.write_text("".join(lines), encoding="utf-8")

    man = compress_ndjson(src, lines_per_frame=100, level=5)
    assert man.mode == "ndjson"
    assert man.frame_count == 3
    assert verify_manifest(manifest_path_for(man.output)) is True

    restored = decompress_file(man.output, tmp_path / "events.restored.ndjson")
    assert restored.read_bytes() == src.read_bytes()
