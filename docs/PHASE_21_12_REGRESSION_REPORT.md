# DynaCompress — Phase 21.12 Regression Report

**Date:** 2026-12-30  
**Test Suite:** `pytest -v` | **Linter:** `ruff check src tests`

---

## 1. New Phase 21.12 Performance & Streaming Regression Tests

Added [test_phase21_12_performance_regression.py](file:///c:/Users/91945/Downloads/IIP%20Projects%20-%20DSA-20261228T193938Z-1-001/DynaCompress/tests/test_phase21_12_performance_regression.py) (3 tests):

1. `test_single_pass_compress_determinism_and_manifest_verify`: Verifies identical compressed bytes across repeated runs, exact single-pass SHA-256 manifest, `verify_manifest()`, and lossless decompression.
2. `test_parallel_frames_single_pass_sha256_and_roundtrip`: Verifies multi-frame parallel zstd compression (`threads=2`, `parallel=True`), single-pass SHA-256, `verify_manifest()`, and exact round-trip bytes.
3. `test_large_file_streaming_bounded_memory`: Verifies 8 MiB `zstd` compression and `verify_manifest()` stay below `16 MiB` traced peak memory (`tracemalloc`).

---

## 2. Existing Stream Validation Tests

All 8 tests in `tests/test_phase21_12_stream_validation.py` and all 63 earlier tests continue passing (**74 total tests**).

---

## 3. Preservation Verification

- Rule-based compression remains the default (`strategy.py` unchanged).
- ML remains opt-in (`--strategy ml-experimental`) with unchanged domain restrictions.
- Existing compression formats, trained models (`models/phase21_4/`), and historical datasets/reports are untouched.
