# Phase 21.5 — Runtime Performance Report

- **Cold model load (4 GBDT joblib files + SHA-256 verify):** **`2,834.09 ms`**
- **Mean warm per-file overhead (feature extraction + 18-config inference + optimizer):** **`21.04 ms`** (cached in-process)
