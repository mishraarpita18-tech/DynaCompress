# DynaCompress — Phase 17 Dataset Acquisition & Benchmark Report

**Date:** 2026-12-29  
**ML Model Trained:** **No** (focus strictly on verified dataset generation and benchmark reliability)

## 1. Dataset Acquisition & License Status

| Dataset | Lifecycle Status | Source Actually Used | Files | Raw Bytes | Archive SHA-256 | License / Rights Flag |
| :--- | :--- | :--- | ---: | ---: | :--- | :--- |
| `canterbury` | **TRAINING-READY** (`benchmarked` + in combined bundle) | `zlib-ng/corpora` GitHub mirror (`corpus.canterbury.ac.nz` returned HTTP `503 Service Unavailable`) | 11 | 2,788,958 | `7d4b45f60806650408e254c14477548eb8f4fd0039f3061316834b88ac8b3502` (parent) | Free academic compilation; verify individual author rights |
| `calgary` | **TRAINING-READY** | `zlib-ng/corpora` GitHub mirror (`corpus.canterbury.ac.nz` returned HTTP `503 Service Unavailable`) | 18 | 3,251,493 | `7d4b45f60806650408e254c14477548eb8f4fd0039f3061316834b88ac8b3502` (parent) | Historical academic compilation; verify individual author rights |
| `silesia` | **TRAINING-READY** | `MiloszKrajewski/SilesiaCorpus` (`master.zip`, 12 nested `.zip` files unpacked to `unpacked/`) | 12 | 211,938,580 | `de094aa888ea8f3caaee9094e1452f57a0bfb08877096e82b9ff0eb89ecd790c` | No explicit OSI license file; academic/benchmarking use only unless verified |
| `zlib_ng_corpora` | **DOWNLOADED** | `zlib-ng/corpora` (`master.zip`) | 59 | 101,071,516 (archive) | `7d4b45f60806650408e254c14477548eb8f4fd0039f3061316834b88ac8b3502` | Mixed / respective authors (Snappy BSD-3, Canterbury/Silesia, Neuro NIfTI) |
| `loghub` | **REGISTERED** (isolated) | Not downloaded | 0 | 0 | — | Research/academic use only; cite Zhu et al. (ISSRE 2023) |

**Upstream checksum note:** None of the upstream sources publish pinned SHA-256 digests for these rolling archives; locally computed SHA-256 hashes were recorded in `datasets/metadata/downloads/*.json` without inventing upstream checksums.

## 2. Global SHA-256 Deduplication

- Total file occurrences processed (`canterbury` + `calgary` + `silesia`): **41**
- Unique canonical files (`datasets/metadata/canonical_index.json`): **40**
- Duplicate detected (originals preserved intact): **`calgary/pic` == `canterbury/ptt5`** (`0ec3a75089bb...`, 513,216 B)
- Duplicate benchmark observations removed from combined training bundle: **18** (`714` raw → **`696` globally deduplicated**)

## 3. Benchmark Methodology

- **Separated passes:** Timing runs execute without `tracemalloc`; peak Python memory is measured in a separate `tracemalloc` pass so memory instrumentation does not distort throughput.
- **Dependency metadata recorded:** Python `3.14.6`, `zstandard 0.26.0`, `brotli 1.2.1`, stdlib `gzip`/`bz2`/`lzma`.
- **Resumability & safety:** Per-file incremental JSONL checkpointing (`resume_jsonl`) + raw failure log (`*_failures.jsonl`). Every observation passes byte-size + SHA-256 round-trip verification before acceptance.
- **Execution settings:**
  - `canterbury` (11 files) & `calgary` (18 files): full 18-config matrix, `warmup=1`, `measured=2`, memory pass enabled → **198 + 324 = 522 verified, 0 failed**.
  - `silesia` (12 files): `dickens` resumed from full 18-config (`warmup=1, measured=2`); remaining 7 files `<= 15 MB` ran full 18-config (`warmup=1, measured=1`, memory enabled); 4 largest files (`mozilla` 51 MB, `nci` 34 MB, `samba` 22 MB, `webster` 41 MB) ran 12 core configs across all 5 codecs (`gzip 1/6`, `bz2 6`, `lzma 0/3`, `zstd 1/3/6/9`, `brotli 1/4/6`, `warmup=0, measured=1`, memory skipped for wall-time feasibility) → **192 verified, 0 failed**.

## 4. Actual Aggregate Results (696 Globally Deduplicated Observations)

| Codec | Observations | Mean Ratio | Mean Compress (MiB/s) | Mean Decompress (MiB/s) |
| :--- | ---: | ---: | ---: | ---: |
| `brotli` | 156 | 0.3503 | 43.55 | 65.33 |
| `bz2` | 112 | 0.3149 | 11.82 | 15.28 |
| `gzip` | 116 | 0.4111 | 46.60 | 74.65 |
| `lzma` | 116 | 0.3265 | 9.11 | 23.97 |
| `zstd` | 196 | 0.3534 | 56.09 | 99.22 |

*Note: On the 4 largest Silesia files, `lzma 6`, `bz2 9`, `zstd 15`, and `brotli 9` were omitted, which affects raw mean ratios between `bz2` and `lzma`.*

### Multi-Objective Winner Counts (40 Unique Canonical Files)

- **Pareto-optimal records:** `388 / 696`
- **`FAST`:** `zstd` 22 (`zstd:1`=21), `brotli` 13 (`brotli:1`=12), `gzip` 5 (`gzip:1`=5)
- **`BALANCED`:** `zstd` 26 (`zstd:1`=17, `zstd:3`=9), `brotli` 7 (`brotli:4`=5), `gzip` 3, `lzma` 3, `bz2` 1
- **`MAX`:** `bz2` 23 (`bz2:9`=14, `bz2:6`=6), `lzma` 13 (`lzma:6`=11), `brotli` 4
- **`AUTO`:** `zstd` 25 (`zstd:1`=16, `zstd:3`=9), `brotli` 6, `lzma` 4, `gzip` 3, `bz2` 2

## 5. Generated Training Artifacts & Data Quality Audit

- `datasets/training_data/compression_training_data.jsonl` (`696` deduplicated verified records)
- `datasets/training_data/compression_training_data.csv`
- `datasets/training_data/dataset_manifest.json`
- `datasets/training_data/data_quality_report.json`
- `datasets/metadata/canonical_index.json`
- Splits: `train` (`calgary`, 324 rows, 18 files), `val` (`canterbury`, 180 rows, 10 unique files), `test` (`silesia`, 192 rows, 12 files)
- **Missing/NaN values:** `0`
- **Failed benchmark runs:** `0`
- **IQR outliers (`compression_ratio`):** `55` (expected extreme ratios such as `x-ray`, `sao`, `kennedy.xls`, `ptt5`)
- **Cross-split SHA-256 leakage detected:** **`false`**

## 6. Live End-to-End Codec Verification (`canterbury/alice29.txt`, 148,481 B)

| Codec | Level | Out Bytes | Ratio | Verify | SHA-256 Match |
| :--- | ---: | ---: | ---: | :--- | :--- |
| `gzip` | 6 | 53,908 | 0.3631 | OK | True |
| `bz2` | 6 | 43,102 | 0.2903 | OK | True |
| `lzma` | 6 | 47,876 | 0.3224 | OK | True |
| `zstd` | 6 | 52,323 | 0.3524 | OK | True |
| `brotli` | 6 | 51,186 | 0.3447 | OK | True |

## 7. Remaining Limitations

- Only **40 unique canonical files** exist across Canterbury + Calgary + Silesia — far too small and skewed toward historical/no-extension files (`552 / 714` rows have no extension) to claim production ML generalization.
- Primary `corpus.canterbury.ac.nz` endpoint returned HTTP `503 Service Unavailable`; `zlib-ng/corpora` mirror was used.
- Large Silesia files (`> 15 MB`) used a reduced 12-config matrix with `warmup=0, measured=1` and skipped `tracemalloc` peak memory pass for wall-time feasibility.
- Loghub remains isolated (research/academic license only).
- **No ML model has been trained yet.**
