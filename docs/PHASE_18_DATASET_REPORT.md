# DynaCompress — Phase 18 Dataset Expansion & Standardization Report

**Date:** 2026-12-29  
**ML Model Trained:** **No**  
**Phase 17 Artifacts Preserved:** **Yes** (all Phase 17 CSV/JSONL/manifest/report files untouched; Phase 18 written to `datasets/training_data/phase18/` and `*_p18_features.csv`).

## 1. Dataset Expansion Summary

| Dataset | Source / License | Files | Total Bytes | Benchmark Profile | Verified Obs. | Failed |
| :--- | :--- | ---: | ---: | :--- | ---: | ---: |
| `canterbury` | `zlib-ng/corpora` mirror (academic compilation) | 11 | 2,788,958 | `full_18` | 198 | 0 |
| `calgary` | `zlib-ng/corpora` mirror (academic compilation) | 18 | 3,251,493 | `full_18` | 324 | 0 |
| `silesia` | `MiloszKrajewski/SilesiaCorpus` (no explicit OSI license) | 12 | 211,938,580 | `full_18` (≤15 MB) + `core_12_phase17` (>15 MB) | 192 | 0 |
| `snappy_testdata` | Google Snappy via `zlib-ng/corpora` (BSD-3-Clause) | 7 | 1,742,488 | `full_18` | 126 | 0 |
| `canterbury_artificial` | `zlib-ng/corpora` (academic compilation) | 4 | 300,001 | `full_18` | 72 | 0 |
| `canterbury_misc` | `zlib-ng/corpora` (academic compilation) | 1 | 1,000,000 | `full_18` | 18 | 0 |
| `dynacompress_repo` | DynaCompress repository (MIT) — `.py`, `.md`, `.json`, `.toml`, `.yml` | 24 | — | `full_18` | 432 | 0 |

## 2. Feature Engineering Expansion (`src/dynacompress/intelligence/features.py`)

Added 9 new zero-leakage content & structural features (re-extracted for all 77 file occurrences):
- `alpha_ratio`, `digit_ratio`, `whitespace_ratio`, `punctuation_ratio`, `null_byte_ratio`
- `is_likely_text` (boolean text vs binary classifier)
- `avg_line_length`
- `bigram_unique_ratio` (sampled 2-gram uniqueness compressibility indicator)
- `byte_entropy_ratio_to_max` (`shannon_entropy / 8.0`)

## 3. Standardized Benchmarking & Profile Tagging (`benchmarker.py`)

- Added explicit `benchmark_profile` field (`full_18` vs `core_12_phase17`) to every observation so reduced and full benchmark configurations are never silently mixed.
- All 36 newly added files ran identical `full_18` settings: `warmup=1`, `measured=2`, separated `tracemalloc` peak memory pass, SHA-256 round-trip verification.

## 4. Quality Audit & Reproducible Splits (`datasets/training_data/phase18/`)

- **Total raw records:** `1,362` → **Globally deduplicated:** **`1,344`** (`18` duplicates removed for `calgary/pic == canterbury/ptt5`)
- **Canonical unique files (`phase18_canonical_index.json`):** **`76`** (up from `40` in Phase 17; **+90%**)
- **Missing/NaN values:** `0` | **Failed benchmark runs:** `0` | **Pareto-optimal:** `681`
- **IQR outliers (`compression_ratio`):** `156` (expected for artificial/incompressible/tiny files such as `a.txt`, `aaa.txt`, `fireworks.jpeg`, `random.txt`)
- **Dataset-level splits:**
  - `train`: `594` records (`33` unique files)
  - `val`: `432` records (`24` unique files)
  - `test`: `318` records (`19` unique files)
- **Cross-split SHA-256 leakage detected:** **`false`**

## 5. Verification Results

- `pytest -v` → **`42 passed in 4.14s`** (0 failed, 0 skipped)
- `ruff check src tests` → **`All checks passed!`** (exit `0`)

## 6. Remaining Limitations & Next Step

- While extension diversity improved from 6 extensions to **16 extensions** (`.py`, `.txt`, `.md`, `.yml`, `.json`, `.toml`, `.html`, `.jpeg`, `.pdf`, `.protodata`, `.c`, `.lsp`, `.xls`, `.1`, `.10k`, `.gtb`), larger real-world **JSON/CSV/NDJSON/Parquet/CSS/JS** and commercially cleared log corpora are still desirable before claiming production generalization.
- **Recommended next phase (Phase 19):** Train baseline **Random Forest** and **Gradient Boosting** strategy predictors on `phase18_train.jsonl` (filtering to `benchmark_profile == "full_18"` or evaluating separately), validate on `phase18_val.jsonl` / `phase18_test.jsonl`, and benchmark accuracy & compression savings against the existing rule-based `strategy.py` fallback.
