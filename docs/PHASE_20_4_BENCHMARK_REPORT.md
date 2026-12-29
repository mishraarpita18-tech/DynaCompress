# Phase 20.4 — Controlled Benchmark Report

**Date:** 2026-12-29  
**Historical Artifacts Preserved:** Yes (no historical benchmarks repeated).

- The CLI exposes `--strategy rule-based` (default) and `--strategy ml-experimental` (codec-family selector via `rf_codec_family.joblib`). It does **not** currently expose separate `FAST`/`BALANCED`/`MAX` regression CLI profiles.
- Reference held-out real-file metrics (15 files: `silesia` ≤ 15 MB + `snappy_testdata`) remain documented in [`PHASE_20_3_HISTORICAL_COMPARISON.md`](./PHASE_20_3_HISTORICAL_COMPARISON.md):
  - `rule_based_zstd6`: ratio `0.3838`, comp `53.78 MiB/s`, decomp `133.71 MiB/s`, mem `2.02 MB`
  - `phase20_1_optimizer_FAST`: ratio `0.4340`, comp `175.57 MiB/s`, decomp `158.25 MiB/s`, mem `2.02 MB`
  - `phase20_1_optimizer_BALANCED`: ratio `0.4319`, comp `172.84 MiB/s`, decomp `157.65 MiB/s`, mem `2.01 MB`
  - `phase20_1_optimizer_MAX`: ratio `0.3405`, comp `7.71 MiB/s`, decomp `38.25 MiB/s`, mem `65.68 MB`
