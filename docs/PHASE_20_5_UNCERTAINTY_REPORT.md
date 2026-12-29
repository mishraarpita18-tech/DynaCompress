# Phase 20.5 — Uncertainty Report

- Ensemble disagreement (`std` across `ExtraTreesRegressor.estimators_` in log-byte space) is computed at runtime in `_resolve_ml_experimental()`.
- It is explicitly labeled as **ensemble disagreement**, **not** a calibrated probability of correctness.
- `DEFAULT_MAX_UNCERTAINTY = 0.25` remains provisional pending a multi-corpus validation-only sweep.
