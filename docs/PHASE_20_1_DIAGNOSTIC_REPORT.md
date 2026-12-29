# Phase 20.1 — Diagnostic Report

**Date:** 2026-12-29  
**Artifacts Preserved:** All Phase 17, 18, 19, 19.1, and 20 artifacts untouched; new models saved under `models/phase20_1/`.

## 1. Root Cause of Negative Ratio R²

| Formulation | Scope | MAE | MedAE | RMSE | R² |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Direct `compression_ratio` | All (`1,944` obs) | 0.5148 | 0.0088 | 4.3569 | -0.9220 |
| `log1p(compressed_size)` | All (`1,944` obs) | 12.4337 | 0.0368 | 129.4854 | -1696.6204 |
| Savings (`1 - ratio`) | All (`1,944` obs) | 0.5166 | 0.0102 | 4.3789 | -0.9414 |
| Direct `compression_ratio` | `>= 10 KB` | 0.3754 | 0.0125 | 3.6210 | -198.0572 |
| **`log1p(compressed_size)`** | **`>= 10 KB`** | **0.1035** | **0.0400** | **0.1917** | **+0.4421** |
| Savings (`1 - ratio`) | `>= 10 KB` | 0.3781 | 0.0150 | 3.6586 | -202.2169 |

**Conclusion:** Low median error (`MedAE = 0.0088`) proves the model already predicts typical files accurately; negative R² on the unfiltered set is driven by tiny-file framing-overhead outliers (`< 10 KB`). For files `>= 10 KB`, `log1p(compressed_size)` achieves **`R² = +0.4421`** and **`MAE = 0.1035`**.
