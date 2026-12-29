"""Phase 21.12 automated performance-optimization and streaming regression tests."""

from __future__ import annotations

import hashlib
import tracemalloc
from pathlib import Path

from dynacompress.engine import compress_file, decompress_file, verify_manifest
from dynacompress.manifest import manifest_path_for


def test_single_pass_compress_determinism_and_manifest_verify(tmp_path: Path) -> None:
    """Single-pass hashing must produce identical compressed bytes and valid SHA-256 manifests."""
    src = tmp_path / "payload.json"
    src.write_bytes(b'{"k":"value","n":12345}\n' * 3000)
    expected_sha = hashlib.sha256(src.read_bytes()).hexdigest()

    out1 = tmp_path / "out1.zst"
    out2 = tmp_path / "out2.zst"
    man1 = compress_file(src, out1, codec="zstd", level=6, overwrite=True)
    man2 = compress_file(src, out2, codec="zstd", level=6, overwrite=True, write_manifest=False)

    assert man1.sha256 == expected_sha
    assert man2.sha256 == expected_sha
    assert out1.read_bytes() == out2.read_bytes()
    assert verify_manifest(manifest_path_for(out1)) is True

    rec = tmp_path / "recovered.json"
    decompress_file(out1, rec, codec="zstd", overwrite=True)
    assert hashlib.sha256(rec.read_bytes()).hexdigest() == expected_sha


def test_parallel_frames_single_pass_sha256_and_roundtrip(tmp_path: Path) -> None:
    """Parallel zstd frame compression must preserve single-pass SHA-256 and round-trip bytes."""
    src = tmp_path / "parallel.txt"
    payload = (b"parallel frame test line 0123456789abcdef\n" * 6000)
    src.write_bytes(payload)
    expected_sha = hashlib.sha256(payload).hexdigest()

    out = tmp_path / "parallel.zst"
    man = compress_file(
        src,
        out,
        codec="zstd",
        level=3,
        chunk_size=64 * 1024,
        threads=2,
        parallel=True,
        overwrite=True,
    )
    assert man.parallel is True
    assert man.frame_count > 1
    assert man.sha256 == expected_sha
    assert verify_manifest(manifest_path_for(out)) is True

    rec = tmp_path / "parallel.out.txt"
    decompress_file(out, rec, codec="zstd", overwrite=True)
    assert rec.read_bytes() == payload


def test_large_file_streaming_bounded_memory(tmp_path: Path) -> None:
    """Streaming 8 MiB zstd compression and verification must stay bounded in memory."""
    src = tmp_path / "large_8m.bin"
    # Deterministic 8 MiB payload with ~5x compressibility (well below 500x guard)
    block = bytearray()
    for i in range(4096):
        block.extend(hashlib.blake2b(i.to_bytes(4, "little"), digest_size=16).digest())
    # 64 KiB varied block repeated 128 times = 8 MiB
    src.write_bytes(bytes(block) * 128)
    out = tmp_path / "large_8m.zst"

    tracemalloc.start()
    man = compress_file(src, out, codec="zstd", level=3, overwrite=True)
    _, comp_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    tracemalloc.start()
    assert verify_manifest(manifest_path_for(out)) is True
    _, verify_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Streaming buffers must stay well below 16 MiB traced peak for an 8 MiB input
    assert comp_peak < 16 * 1024 * 1024
    assert verify_peak < 16 * 1024 * 1024
    assert man.orig_bytes == 8 * 1024 * 1024
