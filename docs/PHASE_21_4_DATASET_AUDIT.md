# Phase 21.4 — Dataset Audit

- **Source:** Verified Phase 21.3 real-world artifacts (`phase21_3_features.csv`, `phase21_3_benchmarks.jsonl`).
- **Total verified observations:** **`9,486`** across **`527` independent real-world files** (`0` synthetic).
- **Files `>= 10 KB`:** **`121`**
- **Splits (strictly repository-grouped):**
  - `trainval` (5-fold leave-one-repo-out CV): **`7,866` obs** (`437` files: `apache_parquet_testing`, `jquery_jquery`, `psf_requests`, `twbs_bootstrap`, `vega_datasets`)
  - `test` (untouched until final evaluation): **`1,620` obs** (`90` files: `pallets_flask`)
