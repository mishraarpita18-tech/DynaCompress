# Phase 21.11.1 — Baseline Architecture Audit

**Date:** 2026-12-29  
**Scope:** Complete pre-validation audit of DynaCompress (`v0.1.0`) prior to Phase 21.11 acceptance, integrity, concurrency, error-recovery, performance, and packaging tests.  
**Preservation Status:** No source code, model weights, datasets, or historical reports were modified during this audit.

---

## 1. Application Entry Points

| Entry Point | Target | Notes |
|---|---|---|
| Console script (`dfc`) | `dynacompress.cli:main` | Defined in `pyproject.toml` `[project.scripts]` |
| Module execution | `dynacompress.__main__` -> `dynacompress.cli:main` | Supports `python -m dynacompress ...` |
| Python library API | `dynacompress.__init__` | Exports `compress_file`, `decompress_file`, `verify_manifest`, `archive_folder`, `extract_archive`, `compress_ndjson`, `choose_strategy`, `analyze_file`, `train_dictionary`, etc. |

---

## 2. CLI Commands and Arguments (`src/dynacompress/cli.py`)

`build_parser()` configures `prog="dfc"`, `--version` (`dynacompress 0.1.0`), and 12 subcommands:

1. `compress <path>` — `-o/--output`, `--mode {auto,fast,balanced,max}` (default `auto`), `--codec {zstd,gzip,bz2,lzma,brotli,store}`, `--level`, `--chunk-size`, `--threads` (default `1`), `--parallel`, `--dict`, `--overwrite`, `--no-manifest`, `--strategy {rule-based,ml-experimental}` (default `rule-based`), `--ml-diagnostics`.
2. `decompress <path>` — `-o/--output`, `--codec`, `--dict`, `--overwrite`.
3. `verify <manifest>` — `--dict`.
4. `train-dict` — `--glob`, `--root`, `--size`, `-o/--out`, `--overwrite`.
5. `archive <folder>` — `-o/--output`, `--codec {zstd,gzip,bz2,lzma,xz}`, `--level`, `--verify`, `--overwrite`.
6. `extract <archive>` — `-o/--output` (required), `--overwrite`.
7. `ndjson <path>` — `-o/--output`, `--lines-per-frame`, `--level`, `--dict`, `--overwrite`.
8. `detect <path>` — `--mode`.
9. `codecs` — lists codec availability (`zstd`, `gzip`, `bz2`, `lzma`, `brotli`, `store`).
10. `inspect-strategy <path>` — `--mode` (default `balanced`), `--strategy {rule-based,ml-experimental}` (default `rule-based`); read-only JSON diagnostic.
11. `dataset {list,info,download,build-training-data}` — dataset registry and training bundle management.
12. `benchmark {dataset,all}` — multi-level codec benchmarking.

---

## 3. Compression & Decompression Pipelines (`src/dynacompress/engine.py`)

### Compression Pipeline (`compress_file`)
1. Validates `src_path.is_file()` (raises `FileNotFoundError` otherwise).
2. Optionally loads Zstandard dictionary via `DictionaryManager().load(dict_path)`.
3. Calls `choose_strategy(...)` (`src/dynacompress/strategy.py`) unless overridden.
4. Checks `ensure_output_allowed(dst_path, overwrite=overwrite)` (raises `OverwriteError` if destination exists and `overwrite=False`).
5. Computes `orig_sha = sha256_file(src_path)`.
6. Streams input through `selected_codec.compress_stream(...)` (or `_compress_zstd_parallel_frames(...)` when `parallel=True`, `threads > 1`, `zstd`, and `size > max(64 KiB, chunk_size)`) into `atomic_write_bytes(dst_path, overwrite=overwrite)`.
7. Builds `Manifest` (`orig_bytes`, `out_bytes`, `sha256`, `codec`, `level`, `chunk`, `frame_count`, `reason`, etc.) and writes `<output>.dfc.json` atomically unless `write_manifest=False`.

### Decompression Pipeline (`decompress_file` & `verify_manifest`)
1. Validates `src_path.is_file()`.
2. Resolves codec via explicit `codec` argument or `codec_from_path(src_path)` extension mapping (`.store`, `.gz`, `.bz2`, `.xz`, `.lzma`, `.zst`, `.br`).
3. Enforces `ensure_output_allowed(dst_path, overwrite=overwrite)`.
4. Creates `DecompressionGuard(input_bytes, max_output_bytes=10 GiB, max_ratio=500.0)` to guard against decompression bombs.
5. Streams through `selected_codec.decompress_stream(...)` into `atomic_write_bytes(dst_path, overwrite=overwrite)` (writes to a same-directory `.dfc.tmp` file with `os.fsync` and atomically `os.replace`s on success; unlinks temp file on any exception).
6. `verify_manifest()` loads `.dfc.json`, checks compressed artifact size == `man.out_bytes`, decompresses to a temp file, and verifies `actual_size == man.orig_bytes` and `sha256_file(tmp_path) == man.sha256`.

---

## 4. Strategy Selection, ML Eligibility, Model Loading & Feature Extraction

### Rule-Based Default (`src/dynacompress/strategy.py`)
- `choose_strategy()` analyzes the file via `detector.analyze_file()` (size, magic bytes, entropy, text/structured heuristics) and selects:
  - `store` for empty files (`0` bytes) or already-compressed/high-entropy files (except `mode="max"`).
  - `zstd` level 3 (`fast`), level 6 (`balanced`), level 5/7/8/9 (`auto` depending on content), or `brotli:9` / `lzma:6` (`max`).

### ML Eligibility Gate (`src/dynacompress/intelligence/eligibility.py`)
- `ML_MIN_FILE_SIZE_BYTES = 10_240` (10 KiB).
- `ML_SUPPORTED_EXTENSIONS`: 14 explicitly allowlisted text extensions (`.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.txt`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ndjson`, `.jsonl`).
- `evaluate_ml_eligibility()` checks:
  1. File exists (`is_file()`).
  2. `requested_strategy == "ml-experimental"`.
  3. `file_size_bytes >= 10_240`.
  4. `extension in ML_SUPPORTED_EXTENSIONS` (binary files such as `.png`, `.jpg`, `.bmp`, `.tif`, `.parquet` are excluded and marked `fallback_required=True`).
  5. `load_verified_phase21_4_models(model_dir)` succeeds.

### Model Loading & Checksum Verification (`load_verified_phase21_4_models`)
- Uses module-level `_CACHE_LOCK = threading.Lock()` and `_VERIFIED_MODEL_CACHE`.
- Reads `models/phase21_4/phase21_4_evaluation.json`.
- For each of `("log1p_bytes", "comp_speed", "decomp_speed", "log1p_memory")`:
  - Verifies `.joblib` file exists.
  - Computes SHA-256 of the `.joblib` bytes and compares against `saved_models[name]["sha256"]`.
  - Loads via `joblib.load()`.
  - Verifies `n_features_in_ == 26` (`24` base features + `codec_id` + `level`).
  - Runs a 26-zero smoke prediction and verifies `math.isfinite(pred)`.
- Atomically populates `_VERIFIED_MODEL_CACHE[cache_key]` only after all 4 models pass.

### Feature Extraction & Candidate Optimization (`cli._resolve_ml_experimental`)
- Extracts 24 streaming features via `extract_file_features(p, dataset_id="cli_runtime")`.
- Builds 26-element feature vector per `(codec, level)` candidate in `DEFAULT_CODEC_LEVELS` and validates finiteness with `validate_feature_row()`.
- Predicts `log1p_bytes`, `comp_speed`, `decomp_speed`, `log1p_memory` and calls `select_optimal_candidate_guarded()`.
- Falls back to rule-based `(None, None)` on any eligibility failure, invalid feature vector, guard rejection, or runtime exception.

---

## 5. Identified Risks, Defects & Gaps (To Be Verified in Phases 21.11.2–21.11.9)

1. **Manifest-less Zstandard / Store Empty & Truncated Stream Handling (`src/dynacompress/codecs.py`):**
   - `ZstdCodec.decompress_stream()` uses `dctx.stream_reader(src, read_across_frames=True, closefd=False)` which may return `b""` on 0-byte or truncated streams without raising `CorruptedDataError`. To be tested empirically in Phase 21.11.6.
2. **Unhandled `PermissionError` in `cli.py`:**
   - `cli.main()` catches `(DynaCompressError, FileNotFoundError, NotADirectoryError, ValueError)`, but not `PermissionError` (`OSError`). A permission-denied input or output would raise an unhandled traceback instead of exiting cleanly with code `1`.
3. **Packaging & Cross-Directory ML Dependencies (`pyproject.toml`, `cli.py`, `eligibility.py`):**
   - `pyproject.toml` declares only `dependencies = ["zstandard>=0.22.0", "brotli>=1.1.0"]`. `scikit-learn`, `joblib`, and `numpy` are not declared in `dependencies` or `[project.optional-dependencies]`.
   - `eligibility.py` imports `joblib` and `numpy` at module top level; if `dynacompress` is installed in a clean venv without `scikit-learn`/`joblib`/`numpy`, importing `dynacompress.intelligence.eligibility` fails with `ModuleNotFoundError`.
   - `cli.py` resolves `models/phase21_4` relative to the current working directory (`Path("models/phase21_4")`), and `models/phase21_4/` is not bundled as package data in `pyproject.toml`. Running `dfc --strategy ml-experimental` from outside the repo root will fall back to rule-based due to missing model directory.
4. **Stale `dist/` Artifacts:**
   - `DynaCompress/dist/dynacompress-0.1.0.{whl,tar.gz}` exist from initial v0.1.0 build (pre-Phase 16) and need rebuilding and clean-venv verification.
