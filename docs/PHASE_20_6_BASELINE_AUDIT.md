# Phase 20.6 — Baseline & Integrity Audit

**Date:** 2026-12-29

- Phase 17–20.5 datasets, models, and reports verified intact on disk.
- `cli.py:_resolve_ml_experimental()` loads `models/phase20_1/extra_trees_{log1p_bytes,comp_speed,decomp_speed}.joblib` and routes all 18 `(codec, level)` candidates through `select_optimal_candidate_guarded()`.
- Rule-based `strategy.py` remains the unchanged default production strategy.
