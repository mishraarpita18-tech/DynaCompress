# DynaCompress — Phase 21.10 Domain Eligibility Report

**Date:** 2026-12-30
**Module:** `src/dynacompress/intelligence/eligibility.py`
**Status:** **COMPLETED**

---

## 1. Eligibility Gate Specification

Centralized in `evaluate_ml_eligibility()` returning a frozen `EligibilityResult` dataclass:

1. **File existence check:** Missing files return `eligible=False`, `fallback_required=True`.
2. **Explicit opt-in gate:** Any `requested_strategy != "ml-experimental"` returns `eligible=False`, `fallback_required=False` (preserves rule-based default).
3. **Minimum file size gate:** `ML_MIN_FILE_SIZE_BYTES = 10_240` (10 KiB). Files `< 10,240` bytes return `eligible=False`, `fallback_required=True`.
4. **Extension allowlist gate:** `ML_SUPPORTED_EXTENSIONS` restricts ML to 14 validated text/structured-text extensions:
   `.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.txt`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ndjson`, `.jsonl`.
   Binary and unlisted extensions (e.g., `.png`, `.jpg`, `.bmp`, `.tif`, `.parquet`, `.bin`, or extensionless files) return `eligible=False`, `fallback_required=True`.
5. **Model integrity gate (when `check_models=True`):** Invokes `load_verified_phase21_4_models(model_dir)`; any `FileNotFoundError`, `ValueError`, or `OSError` returns `eligible=False`, `fallback_required=True`.

---

## 2. Test Evidence (`tests/test_phase21_10_eligibility.py`)

- `test_eligibility_default_strategy_stays_rule_based` — **PASSED**
- `test_eligibility_missing_file` — **PASSED**
- `test_eligibility_size_boundaries` (`0`, `1`, `10239`, `10240`, `10241` B) — **PASSED**
- `test_eligibility_extension_allowlist` (all 14 text extensions in `ML_SUPPORTED_EXTENSIONS` allowed, 6 binary extensions rejected) — **PASSED**

---

## 3. Limitations

- Extension allowlist is suffix-based (`Path.suffix.lower()`), not content/MIME-sniffed inside `evaluate_ml_eligibility()`.
