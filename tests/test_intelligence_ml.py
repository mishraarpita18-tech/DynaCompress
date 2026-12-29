"""Tests for Phase 19 safe ML strategy prediction interface and fallback behavior."""

from __future__ import annotations

from pathlib import Path

import pytest

from dynacompress.intelligence.features import extract_file_features
from dynacompress.intelligence.ml_predictor import (
    FEATURE_SCHEMA,
    MLStrategyPredictor,
    extract_feature_vector,
    parse_strategy_label,
)


def test_parse_strategy_label_validation() -> None:
    assert parse_strategy_label("zstd:6") == ("zstd", 6)
    assert parse_strategy_label("brotli:9") == ("brotli", 9)
    assert parse_strategy_label("unknown:3") is None
    assert parse_strategy_label("zstd:99") is None
    assert parse_strategy_label("invalid_format") is None


def test_feature_vector_schema_and_missing_error(tmp_path: Path) -> None:
    f = tmp_path / "sample.txt"
    f.write_text("hello world\n" * 50, encoding="utf-8")
    feats = extract_file_features(f, dataset_id="test").to_dict()
    vec = extract_feature_vector(feats)
    assert len(vec) == len(FEATURE_SCHEMA)

    bad = dict(feats)
    del bad["shannon_entropy"]
    with pytest.raises(ValueError, match="Missing required ML input feature"):
        extract_feature_vector(bad)


def test_predictor_falls_back_when_unloaded(tmp_path: Path) -> None:
    f = tmp_path / "sample.log"
    f.write_text("INFO ok\n" * 100, encoding="utf-8")
    feats = extract_file_features(f, dataset_id="test").to_dict()

    pred = MLStrategyPredictor()
    out = pred.predict(feats, file_path=f, mode="balanced")
    assert out.used_fallback is True
    assert out.source == "rule_based"
    assert out.codec == "zstd"


def test_predictor_loads_and_predicts_if_model_exists(tmp_path: Path) -> None:
    model_path = Path("models/baseline/random_forest/model.joblib")
    if not model_path.is_file():
        pytest.skip("Baseline model artifact not present yet")

    f = tmp_path / "sample.txt"
    f.write_text("test line 123456\n" * 100, encoding="utf-8")
    feats = extract_file_features(f, dataset_id="test").to_dict()

    pred = MLStrategyPredictor(model_path, min_confidence=0.0)
    out = pred.predict(feats, file_path=f, mode="balanced")
    assert out.used_fallback is False
    assert out.codec in {"zstd", "gzip", "bz2", "lzma", "brotli", "store"}
    assert 0.0 <= out.confidence <= 1.0
