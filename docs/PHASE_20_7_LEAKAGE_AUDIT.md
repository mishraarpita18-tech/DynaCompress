# Phase 20.7 — Leakage Audit Report

- **Artifact:** [`../models/phase20_7/leakage_audit.json`](../models/phase20_7/leakage_audit.json)
- Confirmed Phase 20.1 saved model (`models/phase20_1/extra_trees_log1p_bytes.joblib`) had `phase18_val.jsonl` (`dynacompress_repo`) **in-sample**.
- Confirmed Phase 20.7 5-fold `GroupKFold` (`file_sha256`) is **100% leakage-free** across all `108` independent files (`72` real/repo + `36` synthetic).
