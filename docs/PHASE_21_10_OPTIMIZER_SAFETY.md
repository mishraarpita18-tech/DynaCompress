# DynaCompress — Phase 21.10 Optimizer Safety Report

**Date:** 2026-12-30
**Modules:** `src/dynacompress/intelligence/optimizer.py`, `src/dynacompress/cli.py`
**Status:** **COMPLETED**

---

## 1. Guarded Optimization & Fallback Controls

1. **Candidate validation (`is_valid_candidate_prediction`):**
   - Validates `codec in VALID_CODECS`, numeric non-boolean `level`, and finite predictions (`pred_ratio`, `pred_comp_mbps`, `pred_decomp_mbps`).
   - Enforces physical plausibility (`0.0 < pred_ratio <= 5.0`, positive throughput) and optional hard constraints (`allowed_codecs`, `allowed_levels`, `max_ratio`, `min_comp_mbps`, `min_decomp_mbps`, `max_memory_mb`, `max_uncertainty`).
2. **Guarded selection (`select_optimal_candidate_guarded`):**
   - Returns `GuardedOptimizerResult(selected=None, used_fallback=True, reason=...)` if all candidates are rejected or domain gates fail.
3. **CLI runtime isolation (`cli._resolve_ml_experimental`):**
   - Gates execution through `evaluate_ml_eligibility()` and `validate_feature_row()` for every `(codec, level)` candidate.
   - Bounds `math.expm1(max(0.0, min(30.0, ...)))` when decoding `log1p_bytes` and `log1p_memory`.
   - Wraps the entire ML resolution path in `try/except Exception`, returning `(None, None, diag)` with `used_fallback=True` so compression falls back to rule-based `choose_strategy()`.

---

## 2. Test Evidence

- `tests/test_intelligence_regression.py` (4 tests covering objectives, validation, out-of-domain/NaN/uncertainty rejection, and hard constraints) — **PASSED**
- `tests/test_cli_ml_experimental.py` (2 tests covering tiny-file fallback and ML diagnostics roundtrip) — **PASSED**

---

## 3. Limitations

- `DEFAULT_MAX_UNCERTAINTY = 0.25` in `optimizer.py` is documented in source as a conservative placeholder rather than a calibrated conformal bound.
- `_resolve_ml_experimental()` does not attach per-candidate uncertainty estimates when calling `select_optimal_candidate_guarded()`.
