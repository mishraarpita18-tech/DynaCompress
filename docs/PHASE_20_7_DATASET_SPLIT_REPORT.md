# Phase 20.7 — Dataset Split Report

- **Independent files:** `108` (`1,944` `full_18` observations)
  - Real / repo: **`72`** files
  - Synthetic (`synthetic_modern_v1`): **`36`** files (kept explicitly separate in evaluation!)
- **Grouping:** Strictly by canonical `file_sha256` inside 5-fold `GroupKFold`. Zero cross-fold file overlap.
