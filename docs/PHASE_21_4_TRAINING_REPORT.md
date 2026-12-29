# Phase 21.4 — Model Training Report

- **Target models saved under `models/phase21_4/`** (SHA-256 checksums in `phase21_4_evaluation.json`):
  - `gradient_boosting_log1p_bytes.joblib`
  - `gradient_boosting_comp_speed.joblib`
  - `gradient_boosting_decomp_speed.joblib`
  - `gradient_boosting_log1p_memory.joblib`
- **Feature schema:** `models/phase21_4/feature_schema.json` (26 features: 24 zero-leakage content features + `codec_id` + `level`).
- **Target transform:** `log1p(compressed_bytes)` → `expm1(pred) / max(1, orig_bytes)`.
- **Random seed:** `42`. All models fit strictly on `trainval` (`pallets_flask` test untouched).
