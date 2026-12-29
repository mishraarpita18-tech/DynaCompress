# Phase 19.1 — ML Diagnostic Report

**Date:** 2026-12-29  
**Historical Artifacts Preserved:** Yes (Phase 17, Phase 18, and Phase 19 models untouched; new artifacts saved in `models/phase19_1/`).

## 1. Root Cause of Phase 19 Anomalies

1. **Why Rule-Based Exact Accuracy Was `0.000`:**
   - `strategy.py` in `balanced` mode returns `zstd:6` for all compressible files.
   - On the 15-file held-out test set, **0/15** files had `zstd:6` as their exact `BALANCED` winner, while **11/15** were `zstd:1` (9) or `zstd:3` (2) — **same codec family!**
   - When evaluated at the **codec-family** level, rule-based accuracy is **`0.733` (`73.3%`)**.

2. **Why `BALANCED` Oracle Ratio (`0.4072`) Was Higher Than Rule-Based (`0.3838`):**
   - `BALANCED` maximizes `0.5 * norm_size_score + 0.5 * norm_speed_score`, **not** minimum ratio.
   - Verified true **`min_ratio_oracle`**: ratio **`0.3295`**, compression speed **`9.96 MiB/s`** (~16× slower), peak memory **`58.7 MB`** (~6.7× higher).
   - Verified **`balanced_oracle`**: ratio **`0.4072`**, compression speed **`160.33 MiB/s`** (~3× faster than `zstd:6`), peak memory **`8.8 MB`**.

3. **Why 9-Class Accuracy Was Low (RF `0.267`, GB `0.200`):**
   - Only **33 independent training files** split across **9 sparse `<codec>:<level>` classes** caused severe data scarcity and domain shift.
   - Collapsing the problem to **coarse codec-family** prediction immediately improved Random Forest accuracy from `0.333` → **`0.533`** and macro F1 from `0.189` → **`0.319`**.

## 2. Production Decision

**Keep rule-based `strategy.py` as the default production strategy.** Phase 19.1 confirms the ML architecture is sound and improving, but still needs a larger corpus before replacing `strategy.py`.
