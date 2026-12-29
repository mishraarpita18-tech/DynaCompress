# Phase 21.2 — Repository Independence Audit

- **Repository overlap across TRAIN/VAL/TEST:** **`0`** (`train`: 4 repos / 337 files, `val`: `twbs_bootstrap` / 100 files, `test`: `pallets_flask` / 90 files).
- **SHA-256 overlap across splits:** **`0`**.
- **Synthetic contamination:** **`0`**.
- **Limitation noted:** Single-repository `val` (`twbs_bootstrap` — web/CSS/JS heavy) and single-repository `test` (`pallets_flask` — Python heavy) create format skew between splits. Recommend multi-repo `GroupKFold` or adding more repos before final generalization claims.
