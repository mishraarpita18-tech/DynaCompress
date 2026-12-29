# Phase 19 — Pre-Training Data Audit

**Date:** 2026-12-29  
**Audited Dataset:** `datasets/training_data/phase18/` (Phase 17 and Phase 18 artifacts preserved untouched)

## 1. Audit Findings

| Check | Result | Details |
| :--- | :--- | :--- |
| Valid canonical file IDs (`file_sha256`) | **PASS** | 76 unique canonical files across 1,344 deduplicated benchmark observations |
| Exact duplicate leakage across splits | **PASS** | `train` (33 files), `val` (24 files), `test` (19 files) have zero SHA-256 overlap |
| Benchmark-derived feature leakage | **PASS** | Zero compression ratio, speed, or codec metrics appear in input feature schema |
| Target-label reproducibility | **PASS** | `is_best_fast`, `is_best_balanced`, `is_best_max`, `is_best_auto` reproducible from benchmark observations |
| Missing/NaN values | **PASS** | `0` missing/NaN/Inf values in Phase 18 numeric fields |
| `benchmark_profile` propagated into JSONL | **FINDING (FIXED)** | `training.py:build_training_records()` did not copy `benchmark_profile` from benchmark rows into merged training JSONL; Phase 19 reconstructs it from file observation count / source benchmark JSONLs (`full_18` = 18 configs, `core_12_phase17` = 12 configs for the 4 Silesia files > 15 MB) |
| Sample size warning | **LIMITATION** | **1,344 observations represent only 76 independent files** (72 `full_18` files + 4 `core_12_phase17` files). Training operates strictly at the **file level** (1 row per unique canonical file) |

## 2. Independent File Counts (`full_18` Only)

- Total unique canonical files in Phase 18: **76**
- `core_12_phase17` files (excluded from direct `full_18` training/comparison): **4** (`silesia`: `mozilla`, `nci`, `samba`, `webster`)
- **`full_18` independent files available for Phase 19:** **72**
  - `train`: **33** files (`calgary`, `canterbury`, `canterbury_artificial`, `canterbury_misc`)
  - `val`: **24** files (`dynacompress_repo`)
  - `test`: **15** files (`silesia` ≤ 15 MB [8] + `snappy_testdata` [7])

## 3. Audit Decision

**Proceed to baseline ML training** strictly on the **72 `full_18` independent files** (grouped by canonical `file_sha256`, zero leakage, rule-based `strategy.py` preserved as mandatory fallback). Do **not** enable ML as the default production strategy.
