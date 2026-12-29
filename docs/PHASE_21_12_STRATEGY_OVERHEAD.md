# DynaCompress — Phase 21.12 Strategy Overhead Report

**Date:** 2026-12-30  
**Measurements:** 1 warmup + 5 repeats (median), 16 KiB `.json` and `.bin` inputs.

---

## 1. Measured Strategy Latencies

| Path | Baseline Med (ms) | Post-Opt Med (ms) | Notes |
|---|---:|---:|---|
| Rule-based `choose_strategy()` (`16 KiB` text) | `2.110` | `2.074` | Production default (unchanged) |
| Feature extraction `extract_file_features()` (`16 KiB` text) | `7.722` | `7.960` | Used only when `--strategy ml-experimental` is requested |
| ML cold-start `_resolve_ml_experimental()` | `2,432.471` | `2,540.931` | Includes disk load + SHA-256 + smoke check of 4 GBDT models |
| ML warm `_resolve_ml_experimental()` | `25.043` | `36.777` | Feature extraction + 4 GBDT predictions across candidate levels |
| ML fallback on binary `.bin` | `0.642` | `0.619` | Fast extension/domain rejection before model load or feature extraction |

---

## 2. Observations

- Rule-based selection remains ~12–18x faster than warm ML (`~2.1 ms` vs `~25–37 ms`) and ~1,200x faster than cold ML (`~2.5 s`).
- Binary fallback (`~0.62 ms`) avoids feature extraction and model loading entirely.
- Note: `diag["load_ms"]` in `_resolve_ml_experimental()` reports `0.0` on cold start because `evaluate_ml_eligibility()` populates `_VERIFIED_MODEL_CACHE` first, and `_load_phase21_4_models()` subsequently hits the cache.
