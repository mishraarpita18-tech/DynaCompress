# Phase 20.7 — Leakage-Free Cross-Validation & Uncertainty Report

**Raw Artifact:** [`../models/phase20_7/phase20_7_oof_evaluation.json`](../models/phase20_7/phase20_7_oof_evaluation.json)

## 1. Out-of-Fold Ratio Metrics (`>= 10 KB`, `1,368` obs)

- **Combined:** `MAE = 0.1035`, `MedAE = 0.0400`, `RMSE = 0.1917`, **`R² = +0.4421`**
- **Real / repo files only:** **`R² = +0.0299`** *(barely above train-mean!)*
- **Synthetic files only:** **`R² = +0.5741`**

## 2. Genuine Out-of-Fold Uncertainty Calibration

- **Ensemble disagreement vs `|pred_ratio - true_ratio|`:** **Pearson `r = +0.4909`** (meaningful error discrimination, though **not** a calibrated probability).

| Threshold | Accept % | Reject % | Accepted MAE | Accepted RMSE |
| ---: | ---: | ---: | ---: | ---: |
| `0.05` | 12.6% | 87.4% | 0.0001 | 0.0002 |
| `0.10` | 21.5% | 78.5% | 0.0001 | 0.0003 |
| `0.15` | 25.6% | 74.4% | 0.0002 | 0.0004 |
| `0.20` | 26.8% | 73.2% | 0.0002 | 0.0004 |
| **`0.25`** | **28.9%** | **71.1%** | **0.0022** | **0.0079** |
| `0.30` | 30.9% | 69.1% | 0.0029 | 0.0095 |
| `0.40` | 34.9% | 65.1% | 0.0050 | 0.0139 |
