# Phase 19.1 — Two-Stage Hierarchical Model Report

**Architecture:** Stage 1 (`rf_codec_family.joblib`) predicts the codec family; Stage 2 predicts compression level within that family (falling back to training-set mode level when a family has `< 4` samples or a single level).

## Held-Out Test Outcomes (15 Independent Files)

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) |
| :--- | ---: | ---: | ---: |
| `rule_based_zstd6` | **0.3838** | 53.78 | 133.71 |
| `orig_rf_9class` | 0.4356 | 120.06 | 121.60 |
| `orig_gb_9class` | 0.4234 | 105.06 | 137.97 |
| **`hierarchical_rf`** | **0.4147** | **127.12** | 104.92 |
| `balanced_oracle` | 0.4072 | 160.33 | 150.48 |
| `min_ratio_oracle` | 0.3295 | 9.96 | 22.90 |

## Assessment

- `hierarchical_rf` outperforms **both** original 9-class classifiers in **both** compression ratio (`0.4147` vs `0.4356` / `0.4234`) and compression throughput (`127.12` vs `120.06` / `105.06 MiB/s`).
- With only 33 training files, Stage-2 level classifiers still have insufficient samples for minority families (`bz2`, `lzma`, `gzip`).
- **Next step (Phase 20):** Expand training corpus to hundreds of diverse modern files (JSON/CSV/NDJSON/Parquet/source/logs) and evaluate per-codec `(ratio, speed)` regressors.
