# DynaCompress Phase 20 Regression Models — Model Card

- **Version:** `0.2.0-experimental` (NOT default production strategy)
- **Artifacts (`DynaCompress/models/phase20/`):** `regressors/extra_trees_{ratio,comp_speed,decomp_speed}.joblib`, `feature_schema/schema_v2.json` (26 features: 24 content features + `codec_id` + `level`), `metadata/model_meta.json`, `evaluation/phase20_evaluation.json`.
- **Training Data:** 108 independent `full_18` files (`1,944` verified observations; 72 public/repo + 36 MIT synthetic modern).
- **Safe Optimizer:** `src/dynacompress/intelligence/optimizer.py` (`FAST`, `BALANCED`, `MAX` explicit weighted utility).
- **Known Limitation:** Raw ratio R² is negative due to tiny-file framing outliers; speed R² is strong (`0.8422`).
