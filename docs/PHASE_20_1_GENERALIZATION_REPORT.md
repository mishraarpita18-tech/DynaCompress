# Phase 20.1 — Generalization Report

- **Operating Domain:** Ratio regression (`log1p(compressed_size)`) achieves positive R² (`+0.4421`) on files **`>= 10 KB`**. Files `< 10 KB` are dominated by fixed codec framing overhead and should rely on rule-based heuristics.
- **Held-Out Real Files:** All 3 optimizer objectives (`FAST`, `BALANCED`, `MAX`) generalized directionally on 15 unseen real files (`silesia` + `snappy_testdata`):
  - `FAST` delivered **3.26× faster compression** (`175.57` vs `53.78 MiB/s`).
  - `MAX` delivered **11.3% smaller compressed size** (`0.3405` vs `0.3838`).
- **Remaining Limitation:** Production default remains rule-based `strategy.py` until additional real-world corpora (especially modern JSON/CSV/logs/Parquet) validate broad generalization beyond 108 files.
