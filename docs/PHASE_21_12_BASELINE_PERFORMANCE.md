# DynaCompress — Phase 21.12 Baseline Performance Report

**Date:** 2026-12-30  
**Baseline Commit:** `8bfbcd9` (`main`)  
**Environment:** Windows 11 (`10.0.26200-SP0`), Python `3.14.6`, `8` logical CPUs

---

## 1. Methodology

- **Warmup & repetitions:** 1 warmup run + 5 measured repetitions (512 KiB matrix) or 3 measured repetitions (8 MiB matrix).
- **Metrics:** Wall-clock time (`time.perf_counter()`), CPU time (`time.process_time()`), median & p95 latency, throughput (MiB/s), compression ratio, and SHA-256 verification.
- **Memory isolation:** Peak traced memory (`tracemalloc`) measured in separate runs from timing.

---

## 2. Baseline Bottlenecks Identified

1. **Double full-file read in `compress_file()` (`src/dynacompress/engine.py`):** Called `sha256_file(src_path)` to hash the entire input file, then opened `src_path` a second time to stream through `compress_stream()`.
2. **Disk temp-file round-trip in `verify_manifest()` (`src/dynacompress/engine.py`):** Created a temporary file (`tempfile.mkstemp`), wrote and `os.fsync()`'d the full decompressed output to disk, then read it back with `sha256_file()`.
3. **Duplicate model-cache check in `_resolve_ml_experimental()` (`src/dynacompress/cli.py`):** `evaluate_ml_eligibility()` populated `_VERIFIED_MODEL_CACHE` first, so the subsequent `_load_phase21_4_models()` call reported `load_ms = 0.0` even on a cold run.

---

## 3. Baseline Summary Measurements (8 MiB)

| Workload | Comp Wall Med (ms) | Comp Throughput (MiB/s) | Decomp Wall Med (ms) | Decomp Throughput (MiB/s) |
|---|---:|---:|---:|---:|
| `store:0` (8 MiB text) | 66.722 | 119.90 | 40.634 | 196.88 |
| `zstd:6` (8 MiB text) | 149.978 | 53.34 | 101.274 | 78.99 |
| `gzip:6` (8 MiB text) | 149.721 | 53.43 | 53.154 | 150.51 |
| `store:0` (8 MiB binary) | 90.926 | 87.98 | 53.873 | 148.50 |
