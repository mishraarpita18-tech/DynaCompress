# Phase 20 — Initial System Audit

**Date:** 2026-12-29  
**Artifacts Preserved:** All Phase 17, 18, 19, and 19.1 datasets, reports, and models remain untouched.

## 1. Existing Coverage & Gaps

- **Current independent files (Phase 18):** `76` unique canonical files (`72` `full_18` + `4` `core_12_phase17`).
- **Missing modern formats:** Limited or zero coverage of **CSS, JavaScript, SVG, XML, NDJSON, CSV, JSON API responses, Markdown docs, and structured application logs** across multiple size buckets.
- **Current feature schema:** 24 zero-leakage streaming content & structural features (`models/metadata/feature_schema.json`).
- **Benchmarking limitations:** The 4 Silesia files `> 15 MB` (`mozilla`, `nci`, `samba`, `webster`) ran a reduced 12-config matrix (`core_12_phase17`) and must remain excluded from direct `full_18` training/evaluation.
- **Model limitations (Phase 19 & 19.1):** Sparse 9-class `<codec>:<level>` classification with only 33 training files yielded poor macro F1 (0.066–0.102). Coarse codec-family classification improved macro F1 to 0.319 and `hierarchical_rf` beat both 9-class models on ratio & speed.
- **Licensing restrictions:** `loghub` remains isolated (research/academic use only). `silesia`, `canterbury`, and `calgary` lack explicit OSI license files and are flagged for verification prior to commercial redistribution.

## 2. Phase 20 Strategy

1. Add a clearly attributed, MIT-licensed synthetic modern workload corpus (`synthetic_modern_v1`, 36 files across 12 formats & 3 size buckets) — **explicitly documented as synthetic** and reporting the shortfall vs the 500-file target.
2. Train **per-config regression models** (`RandomForestRegressor`, `ExtraTreesRegressor`, `GradientBoostingRegressor`, `HistGradientBoostingRegressor`) to predict `compression_ratio` and `compression_speed_mbps` using **grouped file-level cross-validation**.
3. Implement an explicit **Multi-Objective Optimizer** (`FAST`, `BALANCED`, `MAX`) with rule-based fallback; **keep rule-based `strategy.py` as default production strategy.**
