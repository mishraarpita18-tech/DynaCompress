# Phase 20.1 — Final Execution Recovery Briefing

**Date:** 2026-12-29  
**Audit Type:** Recovery audit of existing Phase 20.1 artifacts (no benchmarks or training re-run).  
**Production Default:** **Rule-based `strategy.py`** (ML remains opt-in & experimental).

---

## 1. Execution Completeness Audit

| Deliverable / Experiment | Status | Evidence |
| :--- | :--- | :--- |
| Ratio target comparison (direct, `log1p(compressed_size)`, savings) | **COMPLETED** | Verified in `models/phase20_1/phase20_1_evaluation.json` (`1,944` `full_18` obs) |
| Grouped CV comparison (SHA-256 vs source-family) | **COMPLETED** | Verified in `phase20_1_evaluation.json` (`grouped_cv_comparison`) |
| Peak-memory regression (Extra Trees, RF, GB) | **COMPLETED** | Verified in `phase20_1_evaluation.json` (`peak_memory_regression`) |
| Prediction uncertainty (ensemble std) | **PARTIALLY COMPLETED** | Mean ensemble std (`0.1042`) recorded in `phase20_1_evaluation.json`; runtime rejection threshold not yet wired into `optimizer.py` |
| Optimizer mathematical validation (`FAST`, `BALANCED`, `MAX`) | **COMPLETED** | Documented in `PHASE_20_1_OPTIMIZER_VALIDATION.md`; unit-tested in `tests/test_intelligence_regression.py` |
| Held-out real compression evaluation (15 unseen real files) | **PARTIALLY COMPLETED** | Compared `rule_based_zstd6`, `optimizer_FAST`, `optimizer_BALANCED`, `optimizer_MAX`, and `balanced_oracle` using verified benchmark lookup (did not include Phase 19 RF/GB or Phase 19.1 hierarchical in the same JSON table) |
| Decompression integrity verification | **COMPLETED** | All `1,944` underlying `full_18` benchmark observations passed SHA-256 round-trip verification before entry |
| New dedicated Phase 20.1 unit tests | **NOT COMPLETED** | Existing `48` pytest tests pass; no new tests added specifically for `log1p` ratio targets or memory regression |

---

## 2. Compression-Ratio Target Comparison (`1,944` `full_18` obs)

| Formulation | Scope | MAE | MedAE | RMSE | R² |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Direct `compression_ratio` | All (`1,944`) | 0.5148 | 0.0088 | 4.3569 | -0.9220 |
| `log1p(compressed_size)` | All (`1,944`) | 12.4337 | 0.0368 | 129.4854 | -1696.6204 |
| Savings (`1 - ratio`) | All (`1,944`) | 0.5166 | 0.0102 | 4.3789 | -0.9414 |
| Direct `compression_ratio` | `>= 10 KB` (`1,368`) | 0.3754 | 0.0125 | 3.6210 | -198.0572 |
| **`log1p(compressed_size)`** | **`>= 10 KB` (`1,368`)** | **0.1035** | **0.0400** | **0.1917** | **+0.4421** |
| Savings (`1 - ratio`) | `>= 10 KB` (`1,368`) | 0.3781 | 0.0150 | 3.6586 | -202.2169 |

Tiny-file observations (`< 10 KB`): `576`. Mean ensemble uncertainty std: **`0.1042`**.

## 3. Grouped Validation Comparison (`log1p(compressed_size)`)

| Grouping | Scope | MAE | MedAE | RMSE | R² |
| :--- | :--- | ---: | ---: | ---: | ---: |
| SHA-256 grouped | All (`1,944`) | 12.4337 | 0.0368 | 129.4854 | -1696.6204 |
| Source grouped | All (`1,944`) | 5.2562 | 0.0929 | 52.1460 | -274.3223 |
| SHA-256 grouped | `>= 10 KB` (`1,368`) | **0.1035** | **0.0400** | **0.1917** | **+0.4421** |
| Source grouped | `>= 10 KB` (`1,368`) | 0.1299 | 0.0583 | 0.2061 | +0.3553 |

## 4. Peak-Memory Regression (`log1p(peak_memory_bytes)`)

| Regressor | Log-Space R² | Bytes R² | MAE (MB) |
| :--- | ---: | ---: | ---: |
| **`extra_trees`** | **0.9987** | **0.9998** | **0.072** |
| `random_forest` | 0.9967 | 0.9996 | 0.093 |
| `gradient_boosting` | 0.9964 | 0.9948 | 0.546 |

## 5. Held-Out Real Files Evaluation (15 Real Files: `silesia` ≤ 15 MB + `snappy_testdata`)

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) | Mean Peak Mem (MB) |
| :--- | ---: | ---: | ---: | ---: |
| `rule_based_zstd6` | 0.3838 | 53.78 | 133.71 | 2.02 |
| `phase20_1_optimizer_FAST` | 0.4340 | **175.57** | **158.25** | 2.02 |
| `phase20_1_optimizer_BALANCED` | 0.4319 | **172.84** | **157.65** | **2.01** |
| `phase20_1_optimizer_MAX` | **0.3405** | 7.71 | 38.25 | 65.68 |
| `balanced_oracle` | 0.4072 | 160.33 | 150.48 | 8.38 |

## 6. Historical Artifact Preservation

All verified intact on disk:
- **Phase 17:** `datasets/training_data/{compression_training_data.csv,compression_training_data.jsonl,dataset_manifest.json,data_quality_report.json,combined_*.jsonl}`
- **Phase 18:** `datasets/training_data/phase18/*` (6 files)
- **Phase 19:** `models/baseline/{random_forest,gradient_boosting}/*`, `models/evaluation/phase19_evaluation.json`, `models/metadata/feature_schema.json`
- **Phase 19.1:** `models/phase19_1/*` (4 files)
- **Phase 20:** `models/phase20/*` (6 files)
- **Phase 20.1:** `models/phase20_1/{extra_trees_log1p_bytes.joblib,extra_trees_comp_speed.joblib,extra_trees_decomp_speed.joblib,phase20_1_evaluation.json}`

## 7. Latest Test & Lint Results (Not Re-run)

- **`pytest -v`:** **`48 passed in 7.42s`** (0 failed, 0 skipped)
- **`ruff check src tests`:** **`All checks passed!`** (exit `0`)

## 8. Limitations & Recommended Phase 21 Objectives

1. **Tiny-file domain (`< 10 KB`):** Ratio regression breaks down due to fixed framing overhead; keep rule-based fallback for files `< 10 KB`.
2. **Uncertainty gating:** Mean ensemble std (`0.1042`) is computed offline but not yet enforced as a runtime rejection threshold in `optimizer.py`.
3. **Recommended Phase 21:** Wire `extra_trees_log1p_bytes` + `comp_speed` + `decomp_speed` + ensemble uncertainty threshold into an **opt-in CLI flag** (e.g. `dfc compress --strategy ml-experimental`) while keeping `strategy.py` as default, and continue expanding real-world corpora (JSON/CSV/NDJSON/Parquet/logs).
