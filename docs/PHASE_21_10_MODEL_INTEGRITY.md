# DynaCompress — Phase 21.10 Model Integrity Report

**Date:** 2026-12-30
**Module:** `src/dynacompress/intelligence/eligibility.py`
**Status:** **COMPLETED**

---

## 1. Integrity & Schema Verification Controls

Implemented in `load_verified_phase21_4_models()` and `validate_feature_row()`:

1. **Thread-safe atomic caching:** Protected by `_CACHE_LOCK = threading.Lock()` around `_VERIFIED_MODEL_CACHE`. Cache is populated only after all 4 models in `REQUIRED_MODEL_NAMES` (`log1p_bytes`, `comp_speed`, `decomp_speed`, `log1p_memory`) pass every check.
2. **Metadata presence:** Verifies `phase21_4_evaluation.json` exists and contains `saved_models` entries for all 4 required models.
3. **Pre-load SHA-256 verification:** Computes `hashlib.sha256` of each `.joblib` file and compares against `saved_models[name]["sha256"]` *before* calling `joblib.load()`.
4. **Safe load error handling:** Wraps `joblib.load()` in `try/except Exception` and raises `ValueError` on deserialization failure.
5. **Feature-count check:** Verifies `mdl.n_features_in_ == ML_EXPECTED_FEATURE_COUNT` (`26`: 24 base features from `FEATURE_SCHEMA` + `codec_id` + `level`).
6. **Smoke prediction check:** Runs `mdl.predict(np.zeros((1, 26), dtype=float))` and requires `math.isfinite()`.
7. **Runtime feature-row validation:** `validate_feature_row(vec)` enforces `len(vec) == 26` and finite `int`/`float` values.

---

## 2. Test Evidence

- `test_eligibility_missing_model_dir_and_bad_checksum` (`tests/test_phase21_10_eligibility.py`) — **PASSED**
- `test_validate_feature_row` (`tests/test_phase21_10_eligibility.py`) — **PASSED**
- `test_real_phase21_4_model_load_and_cache` (`tests/test_phase21_10_eligibility.py`) — **PASSED**
- `test_corrupted_model_artifact_with_matching_sha_falls_back_safely` (`tests/test_phase21_11_validation.py`) — **PASSED**

---

## 3. Limitations

- `phase21_4_evaluation.json` itself is trusted as the checksum manifest (no external detached signature).
