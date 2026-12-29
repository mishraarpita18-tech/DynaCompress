# DynaCompress Baseline ML Strategy Predictor — Model Card

- **Version:** `0.1.0` (experimental baseline — **not production default**)
- **Models:** `RandomForestClassifier` (`models/baseline/random_forest/model.joblib`), `GradientBoostingClassifier` (`models/baseline/gradient_boosting/model.joblib`)
- **Task:** Multi-class prediction of `<codec>:<level>` maximizing the `BALANCED` objective (50% normalized compression ratio + 50% normalized speed)
- **Training Data:** 33 independent canonical `full_18` files (validated on 24 files, tested on 15 unseen files)
- **Input Schema:** 24 zero-leakage file features (`models/metadata/feature_schema.json`)
- **Intended Use:** Offline research, baseline comparison, and guarded opt-in evaluation via `MLStrategyPredictor` (always paired with rule-based fallback)
- **Out-of-Scope / Limitations:** Small dataset (72 total independent files) causes severe domain shift between training (`calgary`/`canterbury`), validation (`dynacompress_repo`), and test (`silesia`/`snappy_testdata`). Must **not** replace `strategy.py` without substantially more diverse training data.
