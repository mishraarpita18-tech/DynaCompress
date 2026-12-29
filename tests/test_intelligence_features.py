"""Tests for streaming feature extraction pipeline."""

from __future__ import annotations

import os
from pathlib import Path

from dynacompress.intelligence.features import (
    extract_file_features,
    load_features_csv,
    save_features_csv,
)


def test_extract_features_empty_text_and_streaming_chunks(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    f_empty = extract_file_features(empty, dataset_id="ds1")
    assert f_empty.file_size == 0
    assert f_empty.shannon_entropy == 0.0
    assert f_empty.chunk_count == 0

    # Mixed file: first 64 KiB repetitive text, second 64 KiB random bytes -> high chunk_entropy_std
    mixed = tmp_path / "mixed.dat"
    mixed.write_bytes((b"ABCD\n" * 13_108)[:65_536] + os.urandom(65_536))
    f_mix = extract_file_features(mixed, dataset_id="ds1", chunk_size=65_536)
    assert f_mix.chunk_count == 2
    assert f_mix.chunk_entropy_max > f_mix.chunk_entropy_min
    assert f_mix.chunk_entropy_std > 1.0
    assert f_mix.unique_byte_count > 200
    assert f_mix.repetition_score > 0.0

    # CSV save/load round-trip preserves numeric types.
    csv_path = tmp_path / "features.csv"
    save_features_csv([f_empty, f_mix], csv_path)
    loaded = load_features_csv(csv_path)
    assert len(loaded) == 2
    assert loaded[1]["file_size"] == 131_072
    assert loaded[1]["chunk_count"] == 2
