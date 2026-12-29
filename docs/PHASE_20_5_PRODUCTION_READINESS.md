# Phase 20.5 — Production Readiness Assessment

**Decision:** **Option A — Retain ML as experimental and opt-in.** Rule-based `strategy.py` remains the default production strategy.

- Integration architecture gap is now **closed** (`cli.py` calls the regression `select_optimal_candidate_guarded()` directly with zero silent classifier substitution).
- Promotion still requires: (1) validation-only uncertainty threshold sweep across larger real-world corpora, and (2) expanded JSON/CSV/NDJSON/Parquet/log datasets beyond 108 files.
