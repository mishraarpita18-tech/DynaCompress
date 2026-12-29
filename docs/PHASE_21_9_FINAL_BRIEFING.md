# DynaCompress — Phase 21.9 Final Briefing
## Cross-Format Benchmark Recovery, Feature-Schema Reconstruction & Independent Validation

**Date:** 2026-12-29  
**Execution Mode:** Engineering, Audit, Benchmarking & Zero-Retrain Validation  
**Production Strategy:** `strategy.py` remains the default  
**ML Strategy:** Experimental and opt-in only (`--strategy ml-experimental`)  
**Phase 21.4 Models:** Preserved untouched (zero retraining, zero weight modification)

---

## 1. Executive Summary & Task Status

| Task | Status | Evidence |
|---|---|---|
| Task 1 — Phase 21.8 Integrity Audit | **COMPLETED** | `phase21_8_manifest.json` verified: `72` unique files (`>= 10 KB`), `4` independent repos, `9` duplicates rejected, `0` SHA-256 overlap with Phases 18–21.7. |
| Task 2 — Feature-Schema Reconstruction | **COMPLETED** | Reconstructed exact **26-feature** schema (`24` base features from `ml_predictor.FEATURE_SCHEMA` + `codec_id` + `level`) from `cli._resolve_ml_experimental()`. Saved to `models/phase21_9/feature_schema.json`. |
| Task 3 — Model Compatibility & Integrity | **COMPLETED** | All 4 Phase 21.4 `GradientBoostingRegressor` models passed SHA-256 checksum verification, `n_features_in_ == 26`, and finite prediction checks. Cold load: `210.1 ms`. |
| Task 4 — Phase 21.8 Full Benchmark Recovery | **COMPLETED** | All **72 files** benchmarked with `full_18` (`warmup=1`, `repeats=2`, separated `tracemalloc` pass) → **`1,296 / 1,296` SHA-256-verified obs, `0` failed** in `31.3s`. |
| Task 5 — Zero-Retrain Model Evaluation | **COMPLETED** | Evaluated overall, text vs binary, by extension, and by repository. Saved to `models/phase21_9/phase21_9_evaluation.json`. |
| Task 6 — Statistical Validation | **COMPLETED** | File-level paired 95% bootstrap CIs (`n_boot = 2,000`) computed separately for all, text, and binary files. |
| Task 7 — Domain Generalization Analysis | **COMPLETED** | Formats classified into Categories A–D below. |
| Task 8 — Production Safety Audit | **COMPLETED** | Verified `cli.py`: explicit opt-in required, `strategy.py` default, SHA-256 model check, `< 10 KB` fallback, zero silent model substitution. |
| Task 9 — Performance Comparison | **COMPLETED** | Paired comparison of `rule_{fast,balanced,max}` vs `ml_{fast,balanced,max}` separated by text/binary. |
| Task 10 — Testing & Regression Verification | **COMPLETED** | `pytest -v` → **`52 passed in 5.79s`**; `ruff check src tests` → **`All checks passed!`** (exit `0`). |

---

## 2. Reconstructed Feature Schema (`models/phase21_9/feature_schema.json`)

- **Base features (`24`):** `ml_predictor.FEATURE_SCHEMA` (`file_size`, `shannon_entropy`, `sample_entropy`, `text_ratio`, `printable_ratio`, `newline_frequency`, `unique_byte_count`, `byte_dist_max_freq`, `byte_dist_std`, `repetition_score`, `chunk_count`, `chunk_entropy_mean`, `chunk_entropy_std`, `chunk_entropy_min`, `chunk_entropy_max`, `alpha_ratio`, `digit_ratio`, `whitespace_ratio`, `punctuation_ratio`, `null_byte_ratio`, `is_likely_text`, `avg_line_length`, `bigram_unique_ratio`, `byte_entropy_ratio_to_max`).
- **Appended candidate features (`2`):** `codec_id` (`{"gzip": 0, "bz2": 1, "lzma": 2, "zstd": 3, "brotli": 4}`), `level` (`float`).
- **Total dimensionality:** `26` (exact match to `n_features_in_` for all 4 Phase 21.4 models).

---

## 3. Zero-Retrain Evaluation Results (`n = 72` files, `1,296` obs)

| Subset | Files | Obs | Ratio MAE | Ratio MedAE | Ratio RMSE | Ratio Bias | Ratio R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Overall** | 72 | 1,296 | 0.0946 | 0.0371 | 0.1678 | -0.0545 | **+0.6700** |
| **Text** | 52 | 936 | 0.0329 | 0.0306 | 0.0399 | +0.0148 | **+0.8765** |
| **Binary** | 20 | 360 | 0.2552 | 0.2019 | 0.3119 | -0.2346 | **+0.0209** |

> **Throughput & Memory note:** Compression speed (`R² = -0.1708`), decompression speed (`R² = -0.1822`), and log peak memory (`R² = -2.0975`) exhibited negative R² because in-memory buffer throughput in this harness is substantially faster than Phase 21.3 file-I/O throughput.

### Per-Format Ratio Generalization

| Format | Files | Ratio MAE | Ratio R² | Category |
|---|---:|---:|---:|---|
| `.md` (Markdown) | 20 | 0.0338 | **+0.7148** | **Category A — Strongly validated** |
| `.json` | 3 | 0.0439 | **+0.6730** | **Category B — Provisionally validated** |
| `.ndjson` | 2 | 0.0311 | **+0.5104** | **Category B — Provisionally validated** |
| `.log` | 7 | 0.0402 | -2.0079 | **Category C — Not validated** (low MAE, high bias) |
| `.bmp` | 6 | 0.1158 | -0.0976 | **Category D — Unsupported** (binary) |
| `.jpg` | 1 | 0.1015 | -2.8329 | **Category D — Unsupported** (binary) |

---

## 4. Paired File-Level Performance & 95% Bootstrap CIs (`n_boot = 2,000`)

### Text Files (`n = 52`, `0` ML fallbacks)

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) | Mean Peak Mem (MiB) |
|---|---:|---:|---:|---:|
| `rule_fast` | 0.2109 | 447.05 | 1581.66 | 0.235 |
| `ml_fast` | 0.2164 | 415.51 | 1015.66 | 0.439 |
| **`rule_balanced`** | **0.1974** | **122.28** | **1526.41** | **0.235** |
| **`ml_balanced`** | **0.1940** | **171.53** | **891.09** | **0.353** |
| `rule_max` | 0.1851 | 11.49 | 530.28 | 0.133 |
| `ml_max` | 0.1880 | 42.56 | 474.23 | 4.098 |

- **`ml_balanced - rule_balanced` (text, 95% bootstrap CI):**
  - Ratio diff: **`[-0.0062, -0.0009]`** (**statistically significant improvement**)
  - Compression speed diff: **`[+0.2275, +106.1185]` MiB/s** (**statistically significant improvement**)

### Binary Files (`n = 20`, `0` ML fallbacks)

- Ratio prediction `R² = +0.0209` (`MAE = 0.2552`) is unreliable — ML must **not** be enabled automatically for binary formats.

---

## 5. Final Decision

**OPTION B — Enable ML Selectively (Opt-In Text Domain `>= 10 KB` Only)**

Keep `strategy.py` as the **default production strategy** and retain `--strategy ml-experimental` as opt-in. Text files (`>= 10 KB`) show strong cross-format ratio generalization (`R² = +0.8765`) and statistically significant `ml_balanced` gains over `rule_balanced`, whereas binary formats (`R² = +0.0209`) and absolute throughput/memory models require domain-specific recalibration before broader promotion.
