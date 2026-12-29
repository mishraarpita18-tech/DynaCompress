"""Centralized ML domain eligibility gating and thread-safe model verification (Phase 21.10)."""

from __future__ import annotations

import hashlib
import json
import math
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from .ml_predictor import FEATURE_SCHEMA

ML_MIN_FILE_SIZE_BYTES = 10_240  # Conservative 10 KiB operating-domain minimum
ML_EXPECTED_FEATURE_COUNT = len(FEATURE_SCHEMA) + 2  # 24 base + codec_id + level = 26
REQUIRED_MODEL_NAMES = ("log1p_bytes", "comp_speed", "decomp_speed", "log1p_memory")

ML_SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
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
    }
)

_CACHE_LOCK = threading.Lock()
_VERIFIED_MODEL_CACHE: dict[str, dict[str, Any]] = {}


@dataclass(frozen=True)
class EligibilityResult:
    """Structured result of evaluating whether a file is eligible for experimental ML."""

    eligible: bool
    strategy_requested: str
    file_size_bytes: int
    extension: str
    model_integrity_ok: bool
    schema_ok: bool
    reason: str
    fallback_required: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize eligibility result to a JSON-compatible dictionary."""
        return asdict(self)


def resolve_default_model_dir(model_dir: str | Path | None = None) -> Path:
    """Resolve the Phase 21.4 model directory, falling back to repo root when CWD differs."""
    default_rel = Path("models/phase21_4")
    if model_dir is not None and Path(model_dir) != default_rel:
        return Path(model_dir)
    if default_rel.is_dir():
        return default_rel
    repo_candidate = Path(__file__).resolve().parents[3] / "models" / "phase21_4"
    if repo_candidate.is_dir():
        return repo_candidate
    return default_rel


def clear_model_cache() -> None:
    """Clear the thread-safe verified model cache (primarily for testing)."""
    with _CACHE_LOCK:
        _VERIFIED_MODEL_CACHE.clear()


def load_verified_phase21_4_models(
    model_dir: str | Path = "models/phase21_4",
) -> tuple[dict, float]:
    """Thread-safely load all four Phase 21.4 GBDT models with SHA-256 and schema verification.

    Raises FileNotFoundError or ValueError on missing/corrupted/incompatible artifacts.
    Never populates a partial cache entry.
    """
    mdir = resolve_default_model_dir(model_dir)
    cache_key = str(mdir.resolve())

    with _CACHE_LOCK:
        if cache_key in _VERIFIED_MODEL_CACHE:
            return _VERIFIED_MODEL_CACHE[cache_key], 0.0

        eval_path = mdir / "phase21_4_evaluation.json"
        if not eval_path.is_file():
            raise FileNotFoundError(f"Phase 21.4 metadata missing at '{eval_path}'.")
        meta = json.loads(eval_path.read_text(encoding="utf-8"))
        saved = meta.get("saved_models", {})

        t0 = time.perf_counter()
        loaded: dict[str, Any] = {}
        for name in REQUIRED_MODEL_NAMES:
            info = saved.get(name)
            if not info:
                raise FileNotFoundError(
                    f"Missing model entry '{name}' in phase21_4_evaluation.json."
                )
            mp = mdir / f"gradient_boosting_{name}.joblib"
            if not mp.is_file():
                raise FileNotFoundError(f"Phase 21.4 model file missing: '{mp}'.")
            digest = hashlib.sha256(mp.read_bytes()).hexdigest()
            expected = str(info.get("sha256", "")).lower()
            if not expected or digest != expected:
                raise ValueError(
                    f"SHA-256 mismatch for '{mp.name}': "
                    f"expected {expected[:12]}, got {digest[:12]}."
                )
            try:
                mdl = joblib.load(mp)
            except Exception as exc:
                raise ValueError(f"Failed to load model artifact '{mp.name}': {exc}") from exc
            n_in = int(getattr(mdl, "n_features_in_", -1))
            if n_in != ML_EXPECTED_FEATURE_COUNT:
                raise ValueError(
                    f"Feature count mismatch for '{mp.name}': "
                    f"expected {ML_EXPECTED_FEATURE_COUNT}, got {n_in}."
                )
            dummy = np.zeros((1, ML_EXPECTED_FEATURE_COUNT), dtype=float)
            pred = float(mdl.predict(dummy)[0])
            if not math.isfinite(pred):
                raise ValueError(f"Non-finite smoke prediction from '{mp.name}': {pred!r}.")
            loaded[name] = mdl

        load_ms = (time.perf_counter() - t0) * 1000.0
        # Populate cache only after all four models pass every check atomically.
        _VERIFIED_MODEL_CACHE[cache_key] = loaded
        return loaded, load_ms


def validate_feature_row(vec: list[float]) -> bool:
    """Return True iff feature vector has expected length and strictly finite values."""
    if len(vec) != ML_EXPECTED_FEATURE_COUNT:
        return False
    return all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in vec)


def evaluate_ml_eligibility(
    path: str | Path,
    *,
    requested_strategy: str = "rule-based",
    model_dir: str | Path = "models/phase21_4",
    check_models: bool = True,
) -> EligibilityResult:
    """Centralized ML domain eligibility gate for DynaCompress."""
    p = Path(path)
    ext = p.suffix.lower()

    if not p.is_file():
        return EligibilityResult(
            eligible=False,
            strategy_requested=requested_strategy,
            file_size_bytes=0,
            extension=ext,
            model_integrity_ok=False,
            schema_ok=False,
            reason=f"Input file not found: '{p}'.",
            fallback_required=True,
        )

    size_b = p.stat().st_size

    if requested_strategy != "ml-experimental":
        return EligibilityResult(
            eligible=False,
            strategy_requested=requested_strategy,
            file_size_bytes=size_b,
            extension=ext,
            model_integrity_ok=False,
            schema_ok=False,
            reason=f"Requested strategy '{requested_strategy}' uses rule-based default.",
            fallback_required=False,
        )

    if size_b < ML_MIN_FILE_SIZE_BYTES:
        return EligibilityResult(
            eligible=False,
            strategy_requested=requested_strategy,
            file_size_bytes=size_b,
            extension=ext,
            model_integrity_ok=False,
            schema_ok=False,
            reason=(
                f"File size {size_b} B below minimum validated operating domain "
                f"({ML_MIN_FILE_SIZE_BYTES} B)."
            ),
            fallback_required=True,
        )

    if ext not in ML_SUPPORTED_EXTENSIONS:
        return EligibilityResult(
            eligible=False,
            strategy_requested=requested_strategy,
            file_size_bytes=size_b,
            extension=ext,
            model_integrity_ok=False,
            schema_ok=False,
            reason=(
                f"Extension '{ext or '(none)'}' is outside the validated ML text allowlist; "
                "using rule-based fallback."
            ),
            fallback_required=True,
        )

    if not check_models:
        return EligibilityResult(
            eligible=True,
            strategy_requested=requested_strategy,
            file_size_bytes=size_b,
            extension=ext,
            model_integrity_ok=True,
            schema_ok=True,
            reason="Eligible by extension and size (model check skipped).",
            fallback_required=False,
        )

    try:
        load_verified_phase21_4_models(model_dir)
    except (FileNotFoundError, ValueError, OSError) as exc:
        return EligibilityResult(
            eligible=False,
            strategy_requested=requested_strategy,
            file_size_bytes=size_b,
            extension=ext,
            model_integrity_ok=False,
            schema_ok=False,
            reason=f"Model integrity/schema check failed: {exc}",
            fallback_required=True,
        )

    return EligibilityResult(
        eligible=True,
        strategy_requested=requested_strategy,
        file_size_bytes=size_b,
        extension=ext,
        model_integrity_ok=True,
        schema_ok=True,
        reason=(
            f"Eligible: '{ext}' in text allowlist, "
            f"size {size_b} B >= {ML_MIN_FILE_SIZE_BYTES} B."
        ),
        fallback_required=False,
    )
