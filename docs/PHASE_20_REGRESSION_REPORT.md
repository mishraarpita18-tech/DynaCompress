# Phase 20 — Regression-Based Compression Intelligence Report

**Date:** 2026-12-29  
**Validation:** 5-fold `GroupKFold` keyed by `file_sha256` (zero file leakage) across **`108` independent `full_18` files** (`1,944` verified observations).

## 5-Fold Grouped CV Results

| Regressor Family | Ratio MAE | Ratio RMSE | Ratio R² | Speed MAE (MiB/s) | Speed R² |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `random_forest` | 0.6124 | — | -0.9972 | 5.98 | 0.8028 |
| **`extra_trees`** *(best MAE & speed R²)* | **0.5177** | — | -0.9357 | **5.78** | **0.8422** |
| `gradient_boosting` | 0.5557 | — | -0.9306 | 7.76 | 0.8072 |
| `hist_gradient_boosting` | 0.8916 | — | -0.5268 | 6.97 | 0.8207 |

*Full JSON metrics including RMSE: [`../models/phase20/evaluation/phase20_evaluation.json`](../models/phase20/evaluation/phase20_evaluation.json).*

## Key Finding

- **Compression throughput prediction is already strong** (`extra_trees` **`R² = 0.8422`**, `MAE = 5.78 MiB/s`).
- **Raw `compression_ratio` R² is negative** due to extreme tiny-file framing overhead outliers (e.g., 1-byte `canterbury_artificial/a.txt`).
- **Decision:** Keep experimental regressors & `optimizer.py` opt-in; **rule-based `strategy.py` remains the production default.**
- **Recommended next step:** Train ratio regressors on `log1p(compression_ratio)` or clipped/filtered files (`>= 1 KB`), and continue expanding real-world corpora toward 500+ independent files.
