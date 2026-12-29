# Phase 20.5 — Architecture Audit

**Date:** 2026-12-29

- **Prior gap (Phase 20.4):** `_resolve_ml_experimental()` loaded `models/phase19_1/rf_codec_family.joblib` (codec-family classifier) instead of the Phase 20.1 regression optimizer.
- **Resolved (Phase 20.5):** `_resolve_ml_experimental()` now loads `models/phase20_1/extra_trees_{log1p_bytes,comp_speed,decomp_speed}.joblib`, applies `expm1(pred) / max(1, file_size)`, computes ensemble disagreement across trees, and delegates final selection to **`select_optimal_candidate_guarded()`**.
- **No silent classifier substitution:** If regression artifacts are missing, it logs the reason and falls back strictly to rule-based `strategy.py`.
