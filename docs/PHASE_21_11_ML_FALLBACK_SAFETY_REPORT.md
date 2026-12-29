# Phase 21.11.4 — ML Eligibility and Fallback Safety Report

**Date:** 2026-12-29  
**Scope:** Validation of `src/dynacompress/intelligence/eligibility.py`, `validate_feature_row()`, and `cli._resolve_ml_experimental()`.  
**Overall Result:** **23 / 24 checks PASS; 1 defect identified (`fail_3_invalid_artifact`)**.

---

## 1. Configured Text Allowlist & Boundary Validation

All **14** configured text extensions in `ML_SUPPORTED_EXTENSIONS` were tested at `12,000 B` (`>= 10,240 B`) against real Phase 21.4 models:

- `.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.txt`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ndjson`, `.jsonl` -> **14 / 14 PASS** (`eligible=True`, `fallback_required=False`).
- Below-threshold `.py` (`600 B < 10,240 B`) -> **PASS** (`eligible=False`, `fallback_required=True`, reason recorded).
- Opt-in preservation (`requested_strategy="rule-based"` on eligible `.py`) -> **PASS** (`eligible=False`, `fallback_required=False`, no model loaded).

---

## 2. Model Failure & Adversarial Scenario Matrix

| # | Scenario | Expected Behavior | Observed Result | Status |
|---|---|---|---|---|
| 1 | Model file / dir missing | Safe fallback with recorded reason | `eligible=False`, `fallback_required=True`, `"Phase 21.4 metadata missing..."` | **PASS** |
| 2 | Model SHA-256 mismatch | Reject tampered artifact, fallback | `eligible=False`, `fallback_required=True`, `"SHA-256 mismatch..."` | **PASS** |
| 3 | Invalid model artifact (corrupted pickle with matching SHA-256) | Safe fallback without crash | `evaluate_ml_eligibility()` raised unhandled `KeyError: 110` from `joblib.load()` | **FAIL (DEFECT)** |
| 4 | Wrong feature count (`n_features_in_ = 10` != `26`) | Reject incompatible model, fallback | `eligible=False`, `fallback_required=True`, `"Feature count mismatch... expected 26, got 10"` | **PASS** |
| 5 | `NaN` feature values | Reject row before prediction | `validate_feature_row()` returned `False` | **PASS** |
| 6 | `Inf` feature values | Reject row before prediction | `validate_feature_row()` returned `False` | **PASS** |
| 7 | Model prediction runtime exception | Catch and fall back to rule-based | `_resolve_ml_experimental()` returned `(None, None)` with `used_fallback=True`, `"ML regression runtime error: boom"` | **PASS** |
| 8 | Incomplete model bundle (missing `comp_speed`) | Reject bundle, fallback | `eligible=False`, `fallback_required=True`, `"Missing model entry 'comp_speed'..."` | **PASS** |

---

## 3. Defect Identified

- **`eligibility.py` (`load_verified_phase21_4_models` / `evaluate_ml_eligibility`):** `evaluate_ml_eligibility()` only catches `(FileNotFoundError, ValueError, OSError)`. When `joblib.load()` encounters a corrupted non-pickle/invalid pickle stream (whose SHA-256 happens to match metadata), `pickle`/`joblib` can raise `KeyError`, `EOFError`, `TypeError`, `AttributeError`, or `pickle.UnpicklingError`, escaping `evaluate_ml_eligibility()`.
- **Recommended Minimal Fix:** Wrap `joblib.load(mp)` in `load_verified_phase21_4_models()` with `try ... except Exception as exc: raise ValueError(...) from exc` so all deserialization failures are normalized into `ValueError` and caught cleanly by `evaluate_ml_eligibility()`.
