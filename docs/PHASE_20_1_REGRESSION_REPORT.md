# Phase 20.1 — Peak Memory & Regression Report

## Peak Memory Regression (`log1p(peak_memory_bytes)`, 5-fold `GroupKFold`)

| Regressor | Log-Space R² | Bytes R² | MAE (MB) |
| :--- | ---: | ---: | ---: |
| **`extra_trees`** | **0.9987** | **0.9998** | **0.072** |
| `random_forest` | 0.9967 | 0.9996 | 0.093 |
| `gradient_boosting` | 0.9964 | 0.9948 | 0.546 |

Peak Python memory (`tracemalloc`) is highly predictable across codecs and file sizes.
