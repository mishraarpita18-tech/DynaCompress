"""Tests for all codec implementations and error handling."""

from __future__ import annotations

import io

import pytest

from dynacompress.codecs import available_codecs, codec_from_path, get_codec
from dynacompress.exceptions import CorruptedDataError, UnsupportedCodecError
from dynacompress.security import DecompressionGuard


@pytest.mark.parametrize("codec_name", ["store", "gzip", "bz2", "lzma", "zstd", "brotli"])
def test_codec_stream_roundtrip(codec_name: str) -> None:
    avail = available_codecs()
    if not avail[codec_name]:
        pytest.skip(f"Codec {codec_name} unavailable")

    codec = get_codec(codec_name)
    payload = (b"DynaCompress codec test line 0123456789abcdef\n") * 500
    compressed = io.BytesIO()
    n_in = codec.compress_stream(io.BytesIO(payload), compressed, level=5, chunk_size=4096)
    assert n_in == len(payload)

    compressed.seek(0)
    restored = io.BytesIO()
    guard = DecompressionGuard(input_bytes=len(compressed.getvalue()))
    n_out = codec.decompress_stream(compressed, restored, guard=guard, chunk_size=4096)
    assert n_out == len(payload)
    assert restored.getvalue() == payload


@pytest.mark.parametrize("codec_name", ["gzip", "bz2", "lzma", "zstd", "brotli"])
def test_corrupted_stream_raises(codec_name: str) -> None:
    if not available_codecs()[codec_name]:
        pytest.skip(f"Codec {codec_name} unavailable")

    codec = get_codec(codec_name)
    garbage = io.BytesIO(b"not-a-valid-compressed-stream-xyz" * 10)
    guard = DecompressionGuard(input_bytes=330)
    with pytest.raises(CorruptedDataError):
        codec.decompress_stream(garbage, io.BytesIO(), guard=guard)


def test_unknown_codec_and_extension() -> None:
    with pytest.raises(UnsupportedCodecError):
        get_codec("unknown_codec")
    with pytest.raises(UnsupportedCodecError):
        codec_from_path("file.qqq")
