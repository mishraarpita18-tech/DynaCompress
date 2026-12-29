# DynaCompress — Dataset Intelligence Pipeline (Phase 16)

> **Status:** Phase 18 Complete — **76 unique canonical files across 7 cleared dataset collections, 1,344 globally deduplicated verified benchmark records, 0 failures, expanded 9 new features, and explicit `benchmark_profile` tagging. NO ML model trained yet.**  
> See full reports: [`PHASE_17_DATASET_REPORT.md`](./PHASE_17_DATASET_REPORT.md) | [`PHASE_18_DATASET_REPORT.md`](./PHASE_18_DATASET_REPORT.md)

## 1. Registered Dataset Sources & License Audit

All 5 corpora are registered in [`datasets/metadata/registry.json`](../datasets/metadata/registry.json) with status `registered`.

| ID | Dataset | Official Source | Est. Size | License / Restrictions | Commercial Use |
| :--- | :--- | :--- | ---: | :--- | :--- |
| `silesia` | Silesia Compression Corpus | https://github.com/MiloszKrajewski/SilesiaCorpus | ~212 MB (uncompressed) | No explicit OSI license file in GitHub mirror; academic/benchmarking use only unless individual file rights are verified. | Unclear — verify required |
| `canterbury` | Canterbury Corpus | https://corpus.canterbury.ac.nz/ | ~2.81 MB (11 std files) | Free academic/benchmarking compilation; individual files remain works of respective authors. | Verify individual files |
| `calgary` | Calgary Corpus | https://corpus.canterbury.ac.nz/descriptions/ | ~3.14 MB (14 std files) | Historical academic/benchmarking compilation; individual files remain works of respective authors. | Verify individual files |
| `loghub` | Loghub | https://github.com/logpai/loghub | ~77 GB full Zenodo (GitHub repo has small samples) | Freely available for research/academic work only. Must cite Zhu et al. (ISSRE 2023) + repo URL. | Restricted (research/academic) |
| `zlib_ng_corpora` | Zlib-ng Compression Corpora | https://github.com/zlib-ng/corpora | ~200 MB (varies) | Mixed / respective authors (includes BSD-3-Clause Snappy testdata, Canterbury/Silesia origins, Neuro NIfTI files). | Verify individual files |

**Important:** Do **not** assume unrestricted commercial use or redistribute downloaded datasets without checking individual component licenses and preserving attribution requirements. Note that `zlib_ng_corpora` overlaps with standalone `silesia`, `canterbury`, and `calgary` files — deduplicate by `file_sha256` before training any ML model.

## 2. Directory Structure & Git Hygiene

```text
datasets/
├── raw/            # Downloaded archives & safely extracted files (gitignored)
├── processed/      # Extracted feature CSVs (gitignored)
├── metadata/
│   ├── registry.json   # Tracked dataset catalog & license audit
│   ├── downloads/      # Per-dataset download provenance JSONs (gitignored)
│   └── benchmarks/     # Verified multi-level benchmark JSONLs (gitignored)
└── training_data/  # Deduplicated training JSONL, splits & quality report (gitignored)
```

## 3. Download Procedures (Explicit Only)

DynaCompress never auto-downloads large corpora. Fetch datasets individually:

```bash
dfc dataset list
dfc dataset info silesia
dfc dataset download canterbury
dfc dataset download silesia
dfc dataset download loghub
```

Manager features (`src/dynacompress/intelligence/downloader.py`):
- HTTP `Range` resume via `.part` temporary files
- Duplicate download avoidance when archive + provenance metadata already match
- Optional SHA-256 verification (deletes mismatched archive on `IntegrityError`)
- Fail-closed zip/tar extraction blocking path traversal (`..`), absolute/Windows paths, symlinks, hardlinks, and device nodes
- Provenance JSON saved to `datasets/metadata/downloads/<id>.json`

## 4. Feature Extraction (`src/dynacompress/intelligence/features.py`)

Uses bounded-memory streaming (`64 KiB` chunks, `256 KiB` prefix sample):
- Identity & format: `dataset_id`, `file_path`, `file_name`, `file_sha256`, `file_size`, `extension`, `mime_type`, `magic_type`
- Byte & entropy statistics: `shannon_entropy`, `sample_entropy`, `text_ratio`, `printable_ratio`, `newline_frequency`, `unique_byte_count`, `byte_dist_max_freq`, `byte_dist_std`, `byte_distribution_top16`
- Structure & variability: `repetition_score` (sampled 8-byte window repeat ratio), `chunk_count`, `chunk_entropy_mean`, `chunk_entropy_std`, `chunk_entropy_min`, `chunk_entropy_max`

Outputs atomic CSV (`datasets/processed/<id>_features.csv`) with consistent zero-values for empty files.

## 5. Multi-Level Benchmark Methodology (`src/dynacompress/intelligence/benchmarker.py`)

- Default matrix:
  - `gzip`: levels `(1, 6, 9)`
  - `bz2`: levels `(1, 6, 9)`
  - `lzma`: levels `(0, 3, 6)`
  - `zstd`: levels `(1, 3, 6, 9, 15)`
  - `brotli`: levels `(1, 4, 6, 9)`
- Separates warm-up runs (`--warmup 1`) from measured repetitions (`--repeats 2`), recording **median** time/size.
- Captures `compression_ratio`, `compress_time_s`, `decompress_time_s`, `compression_speed_mbps`, `decompression_speed_mbps`, `peak_memory_bytes` (`tracemalloc`), `cpu_utilization_pct` (`time.process_time()`), and host `hardware` metadata.
- Every run is round-trip verified with SHA-256 and byte-size equality. Failed or unverified runs are strictly excluded from verified observations.

## 6. Training-Data Schema & Strategy Labeling (`src/dynacompress/intelligence/training.py`)

Each JSONL record merges:
- All content features & provenance (`provenance_dataset_id`, `provenance_file_sha256`)
- Verified benchmark outputs (`codec`, `level`, `compressed_bytes`, `compression_ratio`, `compress_time_s`, `decompress_time_s`, `compression_speed_mbps`, `decompression_speed_mbps`, `peak_memory_bytes`, `cpu_utilization_pct`, `sha256_verified`)
- Host `hardware` dict
- Multi-objective labels: `is_pareto_optimal` (non-dominated on `ratio ↓`, `comp_speed ↑`, `decomp_speed ↑`), `is_best_fast`, `is_best_balanced`, `is_best_max`, `is_best_auto`, `optimal_modes`

## 7. Data Quality & Leakage Prevention

- **Deduplication:** Keyed on `(dataset_id, file_sha256, codec, level)`
- **Missing/NaN validation:** Scans all numeric training fields for `None`, `NaN`, or `Inf`
- **Outlier flagging:** IQR rule on `compression_ratio`
- **Splits (`split_dataset_leakage_free`):**
  - When `>= 3` datasets exist: **dataset-level separation** (zero corpus overlap across train/val/test)
  - Otherwise: **file-level separation** grouped strictly by `file_sha256` so all `(codec, level)` rows for the same file remain in one split
  - Never splits chunks of the same original file across train and test

## 8. Model-Training Roadmap & Integration Architecture

No ML libraries (`scikit-learn`, `xgboost`) are installed and **no model has been trained yet**. Target integration once sufficient validated benchmark rows exist:

```text
Content Detector -> Feature Extractor -> ML Strategy Predictor
  -> Strategy Validator (codec/level/resource/safety checks)
  -> Compression Engine -> Integrity Verifier
```

Existing rule-based `strategy.py` remains the mandatory fallback if the ML predictor is absent, low-confidence, or rejected by validation.
