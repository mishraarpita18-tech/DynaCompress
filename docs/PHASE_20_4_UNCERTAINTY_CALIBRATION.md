# Phase 20.4 — Uncertainty Calibration Report

**Date:** 2026-12-29  
**Status:** **PARTIALLY COMPLETED** (no new training or test-set peeking performed).

- Existing offline ensemble disagreement recorded in Phase 20.1: `mean_ensemble_uncertainty_std = 0.1042` (`models/phase20_1/phase20_1_evaluation.json`).
- **Threshold sweep (`0.05`–`0.40`) on validation-only residuals:** **NOT EXECUTED** in this pass; `DEFAULT_MAX_UNCERTAINTY = 0.25` in `optimizer.py` remains **provisional** and **must not** be interpreted as a calibrated probabilistic confidence estimate.
- **Operating domain enforced:** Files `< 10,000` B always fall back to rule-based `strategy.py`.
