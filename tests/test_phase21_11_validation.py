"""Phase 21.11 validation regression tests for safety fixes discovered during audit."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from dynacompress.cli import main
from dynacompress.intelligence.eligibility import clear_model_cache, evaluate_ml_eligibility


def test_corrupted_model_artifact_with_matching_sha_falls_back_safely(tmp_path: Path) -> None:
    """Corrupted joblib bytes must raise ValueError inside loader and fall back cleanly."""
    clear_model_cache()
    sample = tmp_path / "doc.md"
    sample.write_bytes(b"markdown text " * 1000)

    bad_dir = tmp_path / "bad_art"
    bad_dir.mkdir()
    corrupt_bytes = b"not a valid joblib pickle"
    (bad_dir / "gradient_boosting_log1p_bytes.joblib").write_bytes(corrupt_bytes)
    sha = hashlib.sha256(corrupt_bytes).hexdigest()
    (bad_dir / "phase21_4_evaluation.json").write_text(
        json.dumps({"saved_models": {"log1p_bytes": {"sha256": sha}}}),
        encoding="utf-8",
    )

    res = evaluate_ml_eligibility(sample, requested_strategy="ml-experimental", model_dir=bad_dir)
    assert res.eligible is False
    assert res.model_integrity_ok is False
    assert res.fallback_required is True
    assert "failed to load model artifact" in res.reason.lower()


def test_cli_permission_error_returns_clean_error_exit_1(tmp_path: Path, capsys) -> None:
    """PermissionError on overwrite must exit 1 with ERROR: message, not a raw traceback."""
    src = tmp_path / "in.txt"
    src.write_bytes(b"hello world " * 200)
    ro_out = tmp_path / "readonly.zst"
    ro_out.write_bytes(b"locked")
    os.chmod(ro_out, 0o444)
    try:
        rc = main(["compress", str(src), "-o", str(ro_out), "--overwrite"])
        assert rc == 1
        err = capsys.readouterr().err
        assert "ERROR:" in err
        assert "Traceback" not in err
    finally:
        os.chmod(ro_out, 0o600)
