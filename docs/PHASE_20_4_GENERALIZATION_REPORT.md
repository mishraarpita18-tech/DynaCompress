# Phase 20.4 — Generalization & Segment Analysis

- **Strongest regression domain (Phase 20.2 audit):** `small_10-100KB` (`R² = +0.5801`, `MAE = 0.0539`) and `medium_100KB-1MB` (`R² = +0.5342`, `MAE = 0.1178`).
- **Keep ML disabled / fallback:**
  - `tiny_<10KB` (`R² = -1732.8460`, dominated by fixed codec framing overhead)
  - `large_1-10MB` & `very_large_>10MB` (systematic under-prediction, `mean_signed_err` `-0.2089` / `-0.1762`)
  - Binary files (`R² = -1.6279`, `MedAE = 0.1672`)
- **Missing real-world formats:** Large real-world Parquet, CSS, JS, NDJSON, and cleared commercial log corpora remain absent from the evaluated real-file set.
