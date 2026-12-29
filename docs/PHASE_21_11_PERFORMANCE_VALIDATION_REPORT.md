# Phase 21.11.7 — Performance and Memory Validation Report

**Date:** 2026-12-29  
**Test Corpus:** 15 real-world files `>= 10,240 bytes` from `datasets/raw/` (`10` eligible text files across `.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.xml`, `.ndjson`, `.txt`; `5` ineligible/binary files across `.png`, `.jpg`, `.bmp`, `.tif`, `.parquet`).  
**Protocol:** `1` warmup run + `3` measured repetitions per `(file, strategy)` in `balanced` mode; separate `tracemalloc` pass for peak Python memory; `n_boot = 2,000` paired bootstrap (`ml-experimental` minus `rule-based`).

---

## 1. Model Load & Prediction Latency

| Metric | n | Mean | Median | Std Dev | 95% CI |
|---|---|---|---|---|---|
| Cold model load + SHA-256 verify (ms) | 3 | `647.41` | `27.07` | `1074.63` | `[-568.65, 1863.48]` |
| Warm ML prediction overhead per text file (ms) | 10 | `24.36` | `21.01` | `7.49` | `[19.71, 29.00]` |
| Binary/ineligible gate overhead (ms) | 5 | `0.42` | `0.36` | — | — |

*Note:* The first cold load (`~1,888 ms`) reflects initial disk read + joblib unpickling; subsequent uncached loads with warm OS page cache took `~27 ms`.

---

## 2. Aggregate Summary: Eligible Text Files (`n = 10`)

| Metric | `rule-based` Mean (Median, SD) | `ml-experimental` Mean (Median, SD) | Paired Bootstrap `ML - Rule` (95% CI) | Interpretation |
|---|---|---|---|---|
| Compression Ratio | `0.2459` (`0.2681`, `0.1015`) | `0.2476` (`0.2669`, `0.0987`) | `+0.0017` (`[-0.0053, +0.0079]`) | **Statistically inconclusive** (CI spans 0; small sample `n=10`) |
| Comp Throughput (MiB/s) | `5.097` (`3.451`, `4.755`) | `1.837` (`0.993`, `2.179`) | `-3.2606` (`[-5.0087, -2.0049]`) | **Performance regression** on small-medium files (`14–544 KiB`) due to `~21 ms` ML overhead |
| Decomp Throughput (MiB/s) | `8.423` (`6.031`, `8.165`) | `8.098` (`5.887`, `8.436`) | `-0.3245` (`[-0.8840, +0.2391]`) | **Statistically inconclusive** |
| Peak Memory (KiB) | `2533.0` (`2469.3`, `158.9`) | `2969.4` (`2820.6`, `825.2`) | — | `+17.2%` mean Python heap overhead |
| Total Op Latency (ms) | `21.68` (`13.18`, `13.65`) | `47.44` (`33.26`, `23.16`) | — | `+25.76 ms` mean latency |
| Failure / Fallback Rate | `0.0%` / `0.0%` | `0.0%` / `0.0%` | — | `0` failures, `0` fallbacks on eligible text |

---

## 3. Binary & Ineligible Files (`n = 5`)

| Metric | `rule-based` | `ml-experimental` |
|---|---|---|
| Fallback Rate | `0.0%` | **`100.0%` (`1.0`)** |
| Mean Ratio | `0.8134` (median `1.0000`) | `0.8134` (identical) |
| Failure Rate | `0.0%` | `0.0%` |

---

## 4. Per-File Observations (Eligible Text)

| File | Size (B) | Rule Codec | Rule Ratio | Rule Comp (MiB/s) | ML Codec | ML Ratio | ML Comp (MiB/s) | Warm Pred (ms) |
|---|---|---|---|---|---|---|---|---|
| `benchmarker.py` | 14,639 | `zstd:6` | 0.2676 | 1.764 | `gzip:6` | 0.2635 | 0.551 | 18.44 |
| `00624f623e85_ajax.js` | 23,698 | `zstd:6` | 0.3333 | 2.887 | `brotli:6` | 0.3135 | 0.762 | 20.47 |
| `cp.html` | 24,603 | `zstd:6` | 0.3291 | 2.662 | `gzip:6` | 0.3238 | 0.809 | 21.55 |
| `4df5807d5807_bootstrap.css` | 544,558 | `zstd:6` | 0.0994 | 17.725 | `zstd:3` | 0.1169 | 7.757 | 39.35 |
| `200e7f7f7226_cases.json` | 41,159 | `zstd:6` | 0.0682 | 4.062 | `brotli:4` | 0.0726 | 1.404 | 19.51 |
| `2c53dd42a37d_delta_byte_array_expect.csv` | 98,369 | `zstd:6` | 0.3277 | 6.660 | `brotli:4` | 0.3368 | 2.502 | 24.25 |
| `2048cf76526e_README.md` | 47,567 | `zstd:6` | 0.2685 | 4.015 | `brotli:4` | 0.2702 | 1.176 | 27.60 |
| `000_pom.xml` | 20,404 | `zstd:6` | 0.1676 | 2.493 | `gzip:6` | 0.1657 | 0.728 | 18.98 |
| `051_acsc-2020-008-IOCs.ndjson` | 16,965 | `zstd:6` | 0.2450 | 2.168 | `gzip:6` | 0.2459 | 0.618 | 18.09 |
| `alice29.txt` | 148,481 | `zstd:6` | 0.3524 | 6.537 | `brotli:4` | 0.3672 | 2.060 | 35.33 |

*Conclusion:* Keeping `rule-based` as the default strategy and `ml-experimental` as opt-in is strongly supported by these measurements.
