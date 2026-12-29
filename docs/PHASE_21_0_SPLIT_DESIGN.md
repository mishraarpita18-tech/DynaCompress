# Phase 21.0 — Leakage-Free Splitting Design

- **Primary unit:** Canonical `file_sha256` (no file's benchmark rows ever split across TRAIN/VAL/TEST).
- **Stronger grouping:** Group by **source repository / dataset origin** so files from the same repo (e.g., `apache/parquet-testing` or `twbs/bootstrap`) stay together in a single split.
- **Synthetic separation:** Keep `synthetic_modern_v1` completely out of real-world validation and test splits.
- **Target allocation (500+ real files):** ~70% TRAIN (~350 files), ~15% VAL (~75 files, used for **true out-of-fold uncertainty calibration**), ~15% TEST (~75 files, untouched until final evaluation).
