# Phase 21.4 — Final Execution Briefing

**Date:** 2026-12-29  
**Status:** **COMPLETED** — **`GradientBoostingRegressor`** selected via leave-one-repo-out 5-fold CV on **527 real-world files (`9,486` verified obs)** and evaluated on untouched `pallets_flask`.

- **Key Untouched Test Metrics (`pallets_flask`, 90 real files):**
  - Ratio (all): **`R² = +0.9058`**, `MAE = 0.0993`, `MedAE = 0.0387`
  - Ratio (`>= 10 KB`): **`R² = +0.7440`**, **`MAE = 0.0281`**, `bias = -0.0019`
  - Comp speed: **`R² = +0.7367`**, `MAE = 0.5829 MiB/s`
  - Decomp speed: **`R² = +0.6364`**, `MAE = 0.3602 MiB/s`
  - Peak memory (`log1p`): **`R² = +0.9981`**, `MAE = 0.763 MB`
- **Artifacts:** `models/phase21_4/` (4 joblib models with SHA-256 checksums, `feature_schema.json`, `phase21_4_evaluation.json`) and all 6 `PHASE_21_4_*.md` reports.
- **Production default:** Rule-based `strategy.py` remains unchanged.
