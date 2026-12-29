# Phase 20.5 — Benchmark Report

- Historical real-file reference benchmarks (15 files: `silesia` ≤ 15 MB + `snappy_testdata`) remain preserved in `PHASE_20_3_HISTORICAL_COMPARISON.md` (no duplicate benchmark campaign re-run).
- Runtime `--ml-diagnostics` now reports per-call `overhead_ms`, `pred_ratio`, `pred_comp_mbps`, `pred_decomp_mbps`, `uncertainty`, `used_fallback`, and `rejection_reason`.
