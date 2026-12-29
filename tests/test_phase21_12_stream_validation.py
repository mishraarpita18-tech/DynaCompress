"""Phase 21.12 regression & security tests: Zstandard and GZIP stream validation."""

from __future__ import annotations

import gzip
import hashlib
import io
from pathlib import Path

import pytest
import zstandard as zstd

from dynacompress.codecs import get_codec
from dynacompress.engine import compress_file, decompress_file, verify_manifest
from dynacompress.exceptions import CorruptedDataError, IntegrityError
from dynacompress.security import DecompressionGuard


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# A. Zstandard stream validation
# ---------------------------------------------------------------------------


def test_zstd_rejects_empty_and_truncated_streams() -> None:
    codec = get_codec("zstd")
    payload = b"DynaCompress zstd stream validation line.\n" * 300
    cctx = zstd.ZstdCompressor(level=3, write_checksum=True)
    valid = cctx.compress(payload)

    malformed_cases = [
        ("empty_0b", b""),
        ("truncated_header", valid[:2]),
        ("truncated_mid_frame", valid[: len(valid) // 2]),
        ("missing_frame_termination", valid[:-1]),
        ("corrupted_frame", valid[:10] + bytes([valid[10] ^ 0xFF]) + valid[11:]),
    ]
    for name, bad_data in malformed_cases:
        guard = DecompressionGuard(input_bytes=max(1, len(bad_data)))
        with pytest.raises(CorruptedDataError, match="."):
            codec.decompress_stream(io.BytesIO(bad_data), io.BytesIO(), guard=guard, chunk_size=32)
        assert name  # keep label in tracebacks


def test_zstd_valid_single_empty_and_multiframe_streams() -> None:
    codec = get_codec("zstd")
    cctx = zstd.ZstdCompressor(level=3, write_checksum=True)

    # Valid empty frame (compressed 0-byte payload)
    empty_frame = cctx.compress(b"")
    out_empty = io.BytesIO()
    n_empty = codec.decompress_stream(
        io.BytesIO(empty_frame),
        out_empty,
        guard=DecompressionGuard(input_bytes=len(empty_frame)),
        chunk_size=16,
    )
    assert n_empty == 0
    assert out_empty.getvalue() == b""

    # Valid single frame
    part1 = b"Frame one data.\n" * 200
    part2 = b"Frame two data.\n" * 200
    single = cctx.compress(part1)
    out_single = io.BytesIO()
    n_single = codec.decompress_stream(
        io.BytesIO(single),
        out_single,
        guard=DecompressionGuard(input_bytes=len(single)),
        chunk_size=32,
    )
    assert n_single == len(part1)
    assert _sha256(out_single.getvalue()) == _sha256(part1)

    # Valid multi-frame concatenated stream
    multi = cctx.compress(part1) + cctx.compress(part2)
    out_multi = io.BytesIO()
    n_multi = codec.decompress_stream(
        io.BytesIO(multi),
        out_multi,
        guard=DecompressionGuard(input_bytes=len(multi)),
        chunk_size=32,
    )
    assert n_multi == len(part1) + len(part2)
    assert _sha256(out_multi.getvalue()) == _sha256(part1 + part2)

    # Truncated second frame in multi-frame stream must still fail
    trunc_multi = multi[:-2]
    with pytest.raises(CorruptedDataError):
        codec.decompress_stream(
            io.BytesIO(trunc_multi),
            io.BytesIO(),
            guard=DecompressionGuard(input_bytes=len(trunc_multi)),
            chunk_size=32,
        )


# ---------------------------------------------------------------------------
# B. GZIP stream validation
# ---------------------------------------------------------------------------


def test_gzip_rejects_empty_truncated_and_bad_trailer_streams() -> None:
    codec = get_codec("gzip")
    payload = b"DynaCompress gzip stream validation line.\n" * 300
    valid = gzip.compress(payload)

    bad_crc = bytearray(valid)
    bad_crc[-8] ^= 0xFF
    bad_isize = bytearray(valid)
    bad_isize[-1] ^= 0xFF
    bad_deflate = bytearray(valid)
    mid = len(bad_deflate) // 2
    bad_deflate[mid] ^= 0xFF

    malformed_cases = [
        ("empty_0b", b""),
        ("truncated_header", valid[:5]),
        ("truncated_payload", valid[: len(valid) // 2]),
        ("missing_trailer_8b", valid[:-8]),
        ("missing_trailer_1b", valid[:-1]),
        ("bad_crc", bytes(bad_crc)),
        ("bad_isize", bytes(bad_isize)),
        ("bad_deflate_zlib_error", bytes(bad_deflate)),
    ]
    for name, bad_data in malformed_cases:
        guard = DecompressionGuard(input_bytes=max(1, len(bad_data)))
        with pytest.raises(CorruptedDataError, match="."):
            codec.decompress_stream(io.BytesIO(bad_data), io.BytesIO(), guard=guard, chunk_size=32)
        assert name


def test_gzip_valid_single_empty_and_concatenated_members() -> None:
    codec = get_codec("gzip")

    empty_gz = gzip.compress(b"")
    out_empty = io.BytesIO()
    n_empty = codec.decompress_stream(
        io.BytesIO(empty_gz),
        out_empty,
        guard=DecompressionGuard(input_bytes=len(empty_gz)),
        chunk_size=16,
    )
    assert n_empty == 0
    assert out_empty.getvalue() == b""

    part1 = b"GZIP member one.\n" * 150
    part2 = b"GZIP member two.\n" * 150
    concat = gzip.compress(part1) + gzip.compress(part2)
    out_concat = io.BytesIO()
    n_concat = codec.decompress_stream(
        io.BytesIO(concat),
        out_concat,
        guard=DecompressionGuard(input_bytes=len(concat)),
        chunk_size=32,
    )
    assert n_concat == len(part1) + len(part2)
    assert _sha256(out_concat.getvalue()) == _sha256(part1 + part2)


# ---------------------------------------------------------------------------
# C–J. Manifest-less & Manifest-based end-to-end + large-file streaming
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("codec_name,ext", [("zstd", ".zst"), ("gzip", ".gz")])
def test_manifestless_and_manifest_based_error_recovery(
    tmp_path: Path, codec_name: str, ext: str
) -> None:
    src = tmp_path / "data.txt"
    payload = b"Deterministic end-to-end stream validation content.\n" * 400
    src.write_bytes(payload)

    man = compress_file(src, tmp_path / f"data{ext}", codec=codec_name, overwrite=True)
    comp_path = Path(man.output)
    man_path = Path(f"{comp_path}.dfc.json")
    assert verify_manifest(man_path) is True

    # Manifest-less valid round trip
    restored = tmp_path / "restored.txt"
    decompress_file(comp_path, restored, overwrite=True)
    assert _sha256(restored.read_bytes()) == _sha256(payload)

    # Empty compressed artifact -> manifest-less must raise and leave no output
    empty_comp = tmp_path / f"empty{ext}"
    empty_comp.write_bytes(b"")
    empty_out = tmp_path / "empty_out.txt"
    with pytest.raises(CorruptedDataError):
        decompress_file(empty_comp, empty_out, overwrite=True)
    assert not empty_out.exists()

    # Truncated compressed artifact -> manifest-less must raise and leave no output
    raw = comp_path.read_bytes()
    trunc_comp = tmp_path / f"trunc{ext}"
    trunc_comp.write_bytes(raw[: len(raw) // 2])
    trunc_out = tmp_path / "trunc_out.txt"
    with pytest.raises(CorruptedDataError):
        decompress_file(trunc_comp, trunc_out, overwrite=True)
    assert not trunc_out.exists()

    # Tampered artifact -> manifest-based verify_manifest must raise IntegrityError
    comp_path.write_bytes(raw[: len(raw) // 2])
    with pytest.raises(IntegrityError):
        verify_manifest(man_path)


@pytest.mark.parametrize("codec_name,ext", [("zstd", ".zst"), ("gzip", ".gz")])
def test_large_file_streaming_roundtrip_sha256(
    tmp_path: Path, codec_name: str, ext: str
) -> None:
    # 2.5+ MiB deterministic varied payload (exceeds 1 MiB DEFAULT_IO_CHUNK, < 500x guard ratio)
    lines = [
        f"row={i:06d} val={(i * 2654435761) & 0xFFFFFFFF:08x} text=dynacompress\n".encode()
        for i in range(55_000)
    ]
    payload = b"".join(lines)
    src = tmp_path / "large.log"
    src.write_bytes(payload)

    man = compress_file(
        src,
        tmp_path / f"large{ext}",
        codec=codec_name,
        chunk_size=64 * 1024,
        overwrite=True,
    )
    restored = tmp_path / "large.restored"
    decompress_file(man.output, restored, overwrite=True)
    assert _sha256(restored.read_bytes()) == _sha256(payload)
