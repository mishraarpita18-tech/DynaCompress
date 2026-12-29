"""Tests for Zstandard dictionary training, validation, and compression integration."""

from __future__ import annotations

from pathlib import Path

import pytest

from dynacompress.dictionary import DictionaryManager, train_dictionary
from dynacompress.engine import compress_file, decompress_file, verify_manifest
from dynacompress.exceptions import DictionaryError, IntegrityError
from dynacompress.manifest import manifest_path_for


def test_train_and_use_dictionary(tmp_path: Path) -> None:
    samples = tmp_path / "samples"
    samples.mkdir()
    for i in range(5):
        lines = [
            f'{{"service":"billing","region":"ap-south-1","idx":{j},"status":"ok","msg":"processed"}}\n'
            for j in range(100)
        ]
        (samples / f"s{i}.log").write_text("".join(lines), encoding="utf-8")

    dict_path = tmp_path / "billing.dict"
    info = train_dictionary(
        "samples/*.log",
        root_dir=tmp_path,
        dict_size=16 * 1024,
        output_path=dict_path,
    )
    assert dict_path.is_file()
    assert info.source_files == 5
    assert info.sample_count >= 5

    target = tmp_path / "new.log"
    target.write_text(
        '{"service":"billing","region":"ap-south-1","idx":999,"status":"ok","msg":"processed"}\n'
        * 50,
        encoding="utf-8",
    )
    man = compress_file(target, codec="zstd", level=5, dict_path=dict_path)
    assert man.dict_id == info.dict_id
    assert man.dict_sha256 == info.sha256

    # Missing dict must fail verification.
    with pytest.raises(IntegrityError):
        verify_manifest(manifest_path_for(man.output))

    assert verify_manifest(manifest_path_for(man.output), dict_path=dict_path) is True
    restored = decompress_file(man.output, tmp_path / "new.restored.log", dict_path=dict_path)
    assert restored.read_bytes() == target.read_bytes()


def test_dictionary_sha_mismatch(tmp_path: Path) -> None:
    d = tmp_path / "fake.dict"
    d.write_bytes(b"dictionary bytes")
    with pytest.raises(DictionaryError, match="SHA-256 mismatch"):
        DictionaryManager().load(d, expected_sha256="0" * 64)
