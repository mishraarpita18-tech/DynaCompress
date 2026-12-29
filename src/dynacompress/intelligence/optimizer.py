"""Experimental regression-based multi-objective strategy optimizer (Phase 20).

NOTE: This module is experimental and does NOT replace rule-based `strategy.py`
as the default production strategy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..strategy import VALID_CODECS

OBJECTIVE_WEIGHTS: dict[str, dict[str, float]] = {
    "FAST": {"ratio": 0.10, "comp_speed": 0.70, "decomp_speed": 0.20},
    "BALANCED": {"ratio": 0.50, "comp_speed": 0.35, "decomp_speed": 0.15},
    "MAX": {"ratio": 0.85, "comp_speed": 0.10, "decomp_speed": 0.05},
}

DEFAULT_MAX_UNCERTAINTY = 0.25  # Conservative placeholder; calibrate on validation residuals.
MIN_RECOMMENDED_SIZE_BYTES = 10_000  # Operating domain where log1p ratio R^2 is positive.


@dataclass(frozen=True)
class CandidatePrediction:
    """Predicted performance metrics for a single `(codec, level)` candidate."""

    codec: str
    level: int
    pred_ratio: float
    pred_comp_mbps: float
    pred_decomp_mbps: float
    utility_score: float = 0.0
    uncertainty: float = 0.0


@dataclass(frozen=True)
class GuardedOptimizerResult:
    """Result of uncertainty-gated optimization with explicit fallback flag."""

    selected: CandidatePrediction | None
    used_fallback: bool
    reason: str


def is_valid_candidate_prediction(
    candidate: dict[str, Any],
    *,
    max_uncertainty: float | None = None,
    max_memory_mb: float | None = None,
    min_comp_mbps: float | None = None,
    min_decomp_mbps: float | None = None,
    max_ratio: float | None = None,
    allowed_codecs: set[str] | frozenset[str] | None = None,
    allowed_levels: dict[str, tuple[int, int]] | None = None,
) -> tuple[bool, str]:
    """Validate codec, finiteness, physical bounds, uncertainty, and hard constraints."""
    codec = str(candidate.get("codec", "")).lower()
    if codec not in VALID_CODECS:
        return False, f"Unsupported codec '{codec}'."
    if allowed_codecs is not None and codec not in {c.lower() for c in allowed_codecs}:
        return False, f"Codec '{codec}' disallowed by hard constraint."

    level_raw = candidate.get("level")
    if level_raw is None or not isinstance(level_raw, (int, float)) or isinstance(level_raw, bool):
        return False, "Missing or invalid compression level."
    level = int(level_raw)
    if allowed_levels is not None and codec in allowed_levels:
        lo, hi = allowed_levels[codec]
        if not (lo <= level <= hi):
            return False, f"Level {level} outside allowed range [{lo}, {hi}] for '{codec}'."

    ratio = candidate.get("pred_ratio")
    comp = candidate.get("pred_comp_mbps")
    decomp = candidate.get("pred_decomp_mbps")
    checks = (
        ("pred_ratio", ratio),
        ("pred_comp_mbps", comp),
        ("pred_decomp_mbps", decomp),
    )
    for name, val in checks:
        if val is None or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            return False, f"Non-finite or missing '{name}'."

    r_val, c_val, d_val = float(ratio), float(comp), float(decomp)
    if r_val <= 0.0 or r_val > 5.0:
        return False, f"Physically implausible pred_ratio={r_val:.4f}."
    if c_val <= 0.0 or d_val <= 0.0:
        return False, "Non-positive throughput prediction."

    # Hard constraints (candidates violating these are never selected).
    if max_ratio is not None and r_val > max_ratio:
        return False, f"pred_ratio {r_val:.4f} exceeds max_ratio {max_ratio:.4f}."
    if min_comp_mbps is not None and c_val < min_comp_mbps:
        return False, f"pred_comp_mbps {c_val:.2f} below min_comp_mbps {min_comp_mbps:.2f}."
    if min_decomp_mbps is not None and d_val < min_decomp_mbps:
        return False, f"pred_decomp_mbps {d_val:.2f} below min_decomp_mbps {min_decomp_mbps:.2f}."
    if max_memory_mb is not None and "pred_memory_mb" in candidate:
        mem = candidate["pred_memory_mb"]
        if mem is None or not isinstance(mem, (int, float)) or not math.isfinite(float(mem)):
            return False, "Non-finite pred_memory_mb."
        if float(mem) > max_memory_mb:
            return False, f"pred_memory_mb {float(mem):.2f} exceeds limit {max_memory_mb:.2f}."

    if max_uncertainty is not None and "uncertainty" in candidate:
        unc = candidate["uncertainty"]
        if unc is None or not isinstance(unc, (int, float)) or not math.isfinite(float(unc)):
            return False, "Non-finite uncertainty value."
        if float(unc) > max_uncertainty:
            return (
                False,
                f"Uncertainty {float(unc):.4f} exceeds threshold {max_uncertainty:.4f}.",
            )

    return True, "ok"


def select_optimal_candidate_guarded(
    candidates: list[dict[str, Any]],
    *,
    objective: str = "BALANCED",
    file_size_bytes: int | None = None,
    min_size_bytes: int = MIN_RECOMMENDED_SIZE_BYTES,
    max_uncertainty: float = DEFAULT_MAX_UNCERTAINTY,
    max_memory_mb: float | None = None,
    min_comp_mbps: float | None = None,
    min_decomp_mbps: float | None = None,
    max_ratio: float | None = None,
    allowed_codecs: set[str] | frozenset[str] | None = None,
    allowed_levels: dict[str, tuple[int, int]] | None = None,
) -> GuardedOptimizerResult:
    """Select optimal candidate only when inputs are in-domain, finite, and confident.

    Enforces hard constraints and deterministic tie-breaking; signals `used_fallback=True`
    whenever rule-based `strategy.py` should be used instead.
    """
    if file_size_bytes is not None and file_size_bytes < min_size_bytes:
        return GuardedOptimizerResult(
            selected=None,
            used_fallback=True,
            reason=(
                f"File size {file_size_bytes} B is below operating domain "
                f"({min_size_bytes} B); falling back to rule-based strategy."
            ),
        )

    valid: list[dict[str, Any]] = []
    rejected_reasons: list[str] = []
    for c in candidates:
        ok, msg = is_valid_candidate_prediction(
            c,
            max_uncertainty=max_uncertainty,
            max_memory_mb=max_memory_mb,
            min_comp_mbps=min_comp_mbps,
            min_decomp_mbps=min_decomp_mbps,
            max_ratio=max_ratio,
            allowed_codecs=allowed_codecs,
            allowed_levels=allowed_levels,
        )
        if ok:
            valid.append(c)
        else:
            rejected_reasons.append(msg)

    if not valid:
        detail = rejected_reasons[0] if rejected_reasons else "No candidates provided."
        return GuardedOptimizerResult(
            selected=None,
            used_fallback=True,
            reason=f"All ML candidates rejected ({detail}); falling back to rule-based strategy.",
        )

    # Deterministic ordering before selection guarantees stable tie-breaking.
    valid_sorted = sorted(valid, key=lambda r: (str(r["codec"]).lower(), int(r["level"])))
    winner = select_optimal_candidate(valid_sorted, objective=objective)
    return GuardedOptimizerResult(
        selected=winner,
        used_fallback=False,
        reason=(
            f"Accepted validated {objective.upper()} ML candidate "
            f"{winner.codec}:{winner.level}."
        ),
    )


def select_optimal_candidate(
    candidates: list[dict[str, Any]],
    *,
    objective: str = "BALANCED",
) -> CandidatePrediction:
    """Select the highest-utility valid candidate using explicit normalized weights."""
    mode = objective.upper()
    if mode not in OBJECTIVE_WEIGHTS:
        raise ValueError(f"Unknown objective '{objective}'. Choose from: FAST, BALANCED, MAX.")
    valid = [c for c in candidates if str(c.get("codec", "")).lower() in VALID_CODECS]
    if not valid:
        raise ValueError("No valid codec candidates provided to optimizer.")

    w = OBJECTIVE_WEIGHTS[mode]
    ratios = [float(c["pred_ratio"]) for c in valid]
    comps = [max(0.0, float(c["pred_comp_mbps"])) for c in valid]
    decomps = [max(0.0, float(c["pred_decomp_mbps"])) for c in valid]

    min_r, max_r = min(ratios), max(ratios)
    r_span = max(1e-9, max_r - min_r)
    max_c = max(comps) or 1.0
    max_d = max(decomps) or 1.0

    best: CandidatePrediction | None = None
    for c in valid:
        r_score = 1.0 - ((float(c["pred_ratio"]) - min_r) / r_span)
        c_score = max(0.0, float(c["pred_comp_mbps"])) / max_c
        d_score = max(0.0, float(c["pred_decomp_mbps"])) / max_d
        util = w["ratio"] * r_score + w["comp_speed"] * c_score + w["decomp_speed"] * d_score
        cand = CandidatePrediction(
            codec=str(c["codec"]).lower(),
            level=int(c["level"]),
            pred_ratio=round(float(c["pred_ratio"]), 6),
            pred_comp_mbps=round(float(c["pred_comp_mbps"]), 4),
            pred_decomp_mbps=round(float(c["pred_decomp_mbps"]), 4),
            utility_score=round(util, 6),
        )
        if best is None or cand.utility_score > best.utility_score:
            best = cand
    assert best is not None
    return best
