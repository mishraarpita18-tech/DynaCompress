"""Tests for strategy selector."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dynacompress.strategy import choose_strategy


def test_strategy_modes_on_text(tmp_path: Path) -> None:
    csv_f = tmp_path / "data.csv"
    csv_f.write_text("id,name,val\n" + "1,alice,100\n" * 500, encoding="utf-8")

    p_auto, _ = choose_strategy(csv_f, mode="auto")
    assert p_auto.codec == "zstd"
    assert p_auto.level == 9

    p_fast, _ = choose_strategy(csv_f, mode="fast")
    assert p_fast.codec == "zstd"
    assert p_fast.level == 3

    p_bal, _ = choose_strategy(csv_f, mode="balanced")
    assert p_bal.codec == "zstd"
    assert p_bal.level == 6

    p_max, _ = choose_strategy(csv_f, mode="max")
    assert p_max.codec == "brotli"
    assert p_max.level == 9


def test_strategy_stores_empty_and_already_compressed(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    plan, _ = choose_strategy(empty, mode="auto")
    assert plan.store is True
    assert plan.codec == "store"

    png = tmp_path / "img.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + os.urandom(4096))
    plan_png, _ = choose_strategy(png, mode="auto")
    assert plan_png.store is True

    rnd = tmp_path / "rnd.bin"
    rnd.write_bytes(os.urandom(16384))
    plan_rnd, _ = choose_strategy(rnd, mode="max")
    assert plan_rnd.store is True


def test_strategy_override_and_validation(tmp_path: Path) -> None:
    f = tmp_path / "a.txt"
    f.write_text("hello " * 200, encoding="utf-8")

    plan, _ = choose_strategy(f, codec_override="gzip", level_override=5)
    assert plan.codec == "gzip"
    assert plan.level == 5

    with pytest.raises(ValueError, match="Invalid mode"):
        choose_strategy(f, mode="turbo")

    with pytest.raises(ValueError, match="Invalid codec"):
        choose_strategy(f, codec_override="lz99")
