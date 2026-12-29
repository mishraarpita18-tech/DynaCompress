# DynaCompress — Phase 21.10 Baseline Audit

**Date:** 2026-12-30
**Scope:** Pre-integration baseline state and artifact preservation for Phase 21.10
**Repository Branch:** `main` (HEAD `8ee5cdb`)

---

## 1. Audit Summary

| Check | Status | Evidence |
|---|---|---|
| Rule-based default preserved | **COMPLETED** | `src/dynacompress/strategy.py` (`choose_strategy`) remains the default production path. |
| Phase 21.4 GBDT models preserved | **COMPLETED** | All 4 `.joblib` artifacts and `phase21_4_evaluation.json` exist in `models/phase21_4/` and are verified by SHA-256 in `load_verified_phase21_4_models()`. |
| Historical Phase 17–21.9 artifacts preserved | **COMPLETED** | All historical docs, evaluation JSONs, and model directories remain intact in `docs/` and `models/`. |
| No model retraining performed | **COMPLETED** | Phase 21.10 did not retrain any models; existing Phase 21.4 artifacts (`gradient_boosting_{log1p_bytes,comp_speed,decomp_speed,log1p_memory}.joblib`) are used as-is. |

---

## 2. Verified Baseline Artifacts

- `models/phase21_4/phase21_4_evaluation.json` (schema version `21.4`, `best_model_family: gradient_boosting`, `total_observations: 9486`, `unique_files: 527`, `ge_10kb_files: 121`).
- `models/phase21_4/gradient_boosting_log1p_bytes.joblib`
- `models/phase21_4/gradient_boosting_comp_speed.joblib`
- `models/phase21_4/gradient_boosting_decomp_speed.joblib`
- `models/phase21_4/gradient_boosting_log1p_memory.joblib`

---

## 3. Limitations

- Baseline audit reflects the current repository state at `8ee5cdb` (after Phase 21.10 implementation and subsequent CI dependency fix).
