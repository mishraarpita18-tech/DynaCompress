# Phase 20.6 — Uncertainty Calibration Report

**Date:** 2026-12-29  
**Critical Audit Finding:** `phase18_val.jsonl` (`dynacompress_repo`, 432 obs) was **included in the fit** of `models/phase20_1/extra_trees_log1p_bytes.joblib` (which only held out `silesia` + `snappy_testdata`). Because `ExtraTreesRegressor(max_depth=None)` interpolates training rows exactly, the sweep at thresholds `0.05`–`0.40` returned `100%` accept / `MAE = 0.0` / `RMSE = 0.0` — **in-sample memorization, NOT valid calibration.**

- **Conclusion:** We **reject** using those in-sample numbers to set a production threshold. `DEFAULT_MAX_UNCERTAINTY = 0.25` remains **provisional**.
- **Required for real calibration:** Use out-of-fold (`GroupKFold`) predictions across a larger held-out validation corpus without touching the final test set.
