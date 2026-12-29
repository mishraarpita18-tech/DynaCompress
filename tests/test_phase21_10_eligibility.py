"""Phase 21.10 tests: domain eligibility gating, model integrity, and inspect-strategy CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from dynacompress.cli import main
from dynacompress.intelligence.eligibility import (
    ML_EXPECTED_FEATURE_COUNT,
    ML_MIN_FILE_SIZE_BYTES,
    ML_SUPPORTED_EXTENSIONS,
    clear_model_cache,
    evaluate_ml_eligibility,
    load_verified_phase21_4_models,
    validate_feature_row,
)


def test_eligibility_default_strategy_stays_rule_based(tmp_path: Path) -> None:
    f = tmp_path / "sample.md"
    f.write_bytes(b"hello world " * 1200)
    res = evaluate_ml_eligibility(f, requested_strategy="rule-based", check_models=False)
    assert res.eligible is False
    assert res.fallback_required is False
    assert "rule-based" in res.reason.lower()


def test_eligibility_missing_file(tmp_path: Path) -> None:
    res = evaluate_ml_eligibility(
        tmp_path / "does_not_exist.md",
        requested_strategy="ml-experimental",
        check_models=False,
    )
    assert res.eligible is False
    assert res.fallback_required is True
    assert "not found" in res.reason.lower()


def test_eligibility_size_boundaries(tmp_path: Path) -> None:
    for size, expected in (
        (0, False),
        (1, False),
        (ML_MIN_FILE_SIZE_BYTES - 1, False),
        (ML_MIN_FILE_SIZE_BYTES, True),
        (ML_MIN_FILE_SIZE_BYTES + 1, True),
    ):
        f = tmp_path / f"boundary_{size}.txt"
        f.write_bytes(b"a" * size)
        res = evaluate_ml_eligibility(f, requested_strategy="ml-experimental", check_models=False)
        assert res.eligible is expected, f"size={size}: {res}"
        assert res.fallback_required is (not expected)


def test_eligibility_extension_allowlist(tmp_path: Path) -> None:
    expected_supported = (
        ".py",
        ".js",
        ".html",
        ".css",
        ".json",
        ".csv",
        ".md",
        ".txt",
        ".xml",
        ".yaml",
        ".yml",
        ".toml",
        ".ndjson",
        ".jsonl",
    )
    assert set(expected_supported) == ML_SUPPORTED_EXTENSIONS
    for ext in expected_supported:
        f = tmp_path / f"ok{ext}"
        f.write_bytes(b"x" * ML_MIN_FILE_SIZE_BYTES)
        res = evaluate_ml_eligibility(f, requested_strategy="ml-experimental", check_models=False)
        assert res.eligible is True, f"expected {ext} eligible: {res}"

    for ext in (".png", ".jpg", ".bmp", ".tif", ".parquet", ".bin"):
        f = tmp_path / f"no{ext}"
        f.write_bytes(b"\x89PNG" + b"\x00" * ML_MIN_FILE_SIZE_BYTES)
        res = evaluate_ml_eligibility(f, requested_strategy="ml-experimental", check_models=False)
        assert res.eligible is False, f"expected {ext} ineligible: {res}"
        assert res.fallback_required is True


def test_eligibility_missing_model_dir_and_bad_checksum(tmp_path: Path) -> None:
    clear_model_cache()
    f = tmp_path / "doc.md"
    f.write_bytes(b"text " * 3000)

    res_missing = evaluate_ml_eligibility(
        f,
        requested_strategy="ml-experimental",
        model_dir=tmp_path / "missing_models",
    )
    assert res_missing.eligible is False
    assert res_missing.model_integrity_ok is False
    assert res_missing.fallback_required is True

    bad_dir = tmp_path / "bad_models"
    bad_dir.mkdir()
    (bad_dir / "gradient_boosting_log1p_bytes.joblib").write_bytes(b"corrupted")
    (bad_dir / "phase21_4_evaluation.json").write_text(
        json.dumps({"saved_models": {"log1p_bytes": {"sha256": "0" * 64}}}),
        encoding="utf-8",
    )
    res_bad = evaluate_ml_eligibility(f, requested_strategy="ml-experimental", model_dir=bad_dir)
    assert res_bad.eligible is False
    assert res_bad.model_integrity_ok is False
    assert "sha-256 mismatch" in res_bad.reason.lower()


def test_validate_feature_row() -> None:
    good = [0.0] * ML_EXPECTED_FEATURE_COUNT
    assert validate_feature_row(good) is True
    assert validate_feature_row(good[:-1]) is False
    bad_nan = list(good)
    bad_nan[0] = math.nan
    assert validate_feature_row(bad_nan) is False
    bad_inf = list(good)
    bad_inf[1] = math.inf
    assert validate_feature_row(bad_inf) is False


def test_real_phase21_4_model_load_and_cache() -> None:
    model_dir = Path("models/phase21_4")
    if not model_dir.is_dir():
        return
    clear_model_cache()
    models1, load_ms1 = load_verified_phase21_4_models(model_dir)
    assert len(models1) == 4
    assert load_ms1 >= 0.0
    models2, load_ms2 = load_verified_phase21_4_models(model_dir)
    assert models2 is models1
    assert load_ms2 == 0.0


def test_cli_inspect_strategy_read_only(tmp_path: Path, capsys) -> None:
    f = tmp_path / "sample.png"
    original = b"\x89PNG\r\n\x1a\n" + b"\x00" * ML_MIN_FILE_SIZE_BYTES
    f.write_bytes(original)

    rc = main(["inspect-strategy", str(f), "--strategy", "ml-experimental", "--mode", "balanced"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["extension"] == ".png"
    assert out["ml_eligible"] is False
    assert out["used_fallback"] is True
    assert out["selected_strategy"] == "rule-based"
    assert f.read_bytes() == original


def test_model_discovery_from_outside_repo_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    clear_model_cache()
    sample = tmp_path / "outside.py"
    sample.write_bytes(b"def f():\n    return 42\n" * 600)

    monkeypatch.chdir(tmp_path)
    elig = evaluate_ml_eligibility(sample, requested_strategy="ml-experimental")
    assert elig.eligible is True
    assert elig.model_integrity_ok is True
    assert elig.schema_ok is True

    rc = main(
        ["inspect-strategy", str(sample), "--strategy", "ml-experimental", "--mode", "balanced"]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ml_eligible"] is True
    assert out["model_integrity_ok"] is True
    assert out["prediction_available"] is True
    assert out["used_fallback"] is False
