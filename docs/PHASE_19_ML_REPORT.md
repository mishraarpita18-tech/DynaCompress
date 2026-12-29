# Phase 19 — Baseline ML & Strategy Prediction Report

**Date:** 2026-12-29  
**Production Default Changed:** **No** (rule-based `strategy.py` remains the default production strategy)

## 1. Independent File-Level Dataset (`full_18` Only)

Excluded the 4 `core_12_phase17` Silesia files (`mozilla`, `nci`, `samba`, `webster`) so all models train and evaluate strictly on comparable 18-config benchmark records, grouped by canonical `file_sha256` (zero cross-split leakage):

- **Train:** `33` independent files (`calgary`, `canterbury`, `canterbury_artificial`, `canterbury_misc`) — 9 target classes
- **Validation:** `24` independent files (`dynacompress_repo`) — used for hyperparameter selection only
- **Test:** `15` independent files (`silesia` ≤ 15 MB [8] + `snappy_testdata` [7]) — held out strictly for final evaluation
- **Total independent files:** **`72`** (not 1,344)

## 2. Test Set Results (Held-Out 15 Independent Files, `BALANCED` Objective)

| Strategy | Accuracy | Macro F1 | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Random Forest** (`class_weight="balanced"`) | 0.267 | 0.102 | 0.4356 | 120.06 | 121.60 |
| **Gradient Boosting** | 0.200 | 0.066 | 0.4234 | 105.06 | 137.97 |
| **Rule-Based Baseline** (`strategy.py`) | 0.000 | 0.000 | **0.3838** | 53.78 | 133.71 |
| **Oracle Upper Bound** | 1.000 | 1.000 | 0.4072 | 160.33 | 150.48 |

*Full confusion matrices, feature importances, latencies, and per-class reports are saved in `models/evaluation/phase19_evaluation.json`.*

## 3. Saved Artifacts (`DynaCompress/models/`)

- `models/baseline/random_forest/model.joblib` + `model.meta.json`
- `models/baseline/gradient_boosting/model.joblib` + `model.meta.json`
- `models/metadata/feature_schema.json` (24 zero-leakage features)
- `models/evaluation/phase19_evaluation.json`
- Safe guarded interface: `src/dynacompress/intelligence/ml_predictor.py` (`MLStrategyPredictor` with confidence threshold + mandatory rule-based fallback)

## 4. Engineering Conclusion & Recommendation

- **Do NOT enable ML in production yet.** With only 33 training files split across 9 fine-grained `(codec, level)` labels, both baseline classifiers generalize poorly across unseen domains (`macro_f1` 0.066–0.102) and sacrifice ~10–13% compression ratio vs `zstd:6` (`0.423–0.436` vs `0.384`).
- **Next phase (Phase 20):** Acquire a much larger, diverse corpus (hundreds of independent modern JSON/CSV/NDJSON/Parquet/source/log files), predict **coarse codec family** (`zstd`, `brotli`, `gzip`, `bz2`, `lzma`, `store`) or train **per-codec regressors** for `(ratio, speed)` instead of sparse 9-class `(codec, level)` labels.
