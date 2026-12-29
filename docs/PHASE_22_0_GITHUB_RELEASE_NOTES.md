# DynaCompress v0.1.0 — Release Notes

**DynaCompress** is a cross-platform, content-aware lossless file compression utility written in Python (`>= 3.10`). It combines streaming I/O, deterministic rule-based codec selection, SHA-256 manifest verification, safe directory archiving, Zstandard dictionary training, and an opt-in experimental ML strategy.

---

## Highlights & Capabilities

### Supported Compression Codecs
- **`zstd` (`.zst`)**: Zstandard streaming compression with parallel independent frames (`--parallel --threads N`) and dictionary support (`--dict`).
- **`brotli` (`.br`)**: Streaming Brotli compression (automatically selected for compact text in `--mode max`).
- **`gzip` (`.gz`)**: Python stdlib GZIP with concatenated-member support.
- **`bz2` (`.bz2`)**: Python stdlib BZIP2 block compression.
- **`lzma` (`.xz`)**: Python stdlib LZMA/XZ archival compression.
- **`store` (`.store`)**: Lossless pass-through for empty (`0 B`) or already-compressed/incompressible files.

### CLI Capabilities (`dfc` / `python -m dynacompress`)
- `dfc detect <file>` — Inspect file profile (size, magic bytes, Shannon entropy) and recommended rule-based plan.
- `dfc compress <file>` — Compress using `auto`, `fast`, `balanced`, or `max` modes, optional `--parallel --threads N`, and `.dfc.json` manifest generation.
- `dfc verify <manifest.dfc.json>` — Round-trip decompress and verify exact byte count and SHA-256 digest.
- `dfc decompress <file>` — Safely decompress with atomic writes and overwrite protection (`--overwrite`).
- `dfc codecs` — List supported codecs and runtime availability.
- `dfc inspect-strategy <file>` — Read-only JSON diagnostic for strategy selection and ML eligibility.

### Archive, NDJSON & Dictionary Workflows
- **Safe Archiving (`dfc archive` / `dfc extract`):** Packs directories into compressed tar archives with optional `--verify`, blocking zip-slip traversal (`..`), absolute paths, symlinks, hardlinks, and device/FIFO entries.
- **Frame-Aware NDJSON (`dfc ndjson`):** Compresses `.ndjson`/`.jsonl` files into independent Zstandard frames (`--lines-per-frame`).
- **Dictionary Compression (`dfc train-dict` / `--dict`):** Trains Zstandard dictionaries from sample corpora and validates dictionary SHA-256 digests recorded in `.dfc.json` manifests.

### Experimental ML Strategy & Eligibility Safeguards
- The production default strategy remains **`rule-based`** (`strategy.py`).
- Experimental Phase 21.4 Gradient Boosting optimization is **explicitly opt-in** via `--strategy ml-experimental` and is gated by `src/dynacompress/intelligence/eligibility.py`:
  - Minimum file size: **`10,240 bytes`** (10 KiB).
  - Restricted to **14 allowlisted text extensions**: `.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.txt`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ndjson`, `.jsonl`.
  - Binary files (`.png`, `.jpg`, `.bmp`, `.tif`, `.parquet`, etc.) and unsupported extensions automatically fall back to `rule-based`.
  - SHA-256 model verification, `n_features_in_ == 26` schema checks, finite feature/prediction validation, and thread-safe model caching with automatic rule-based fallback on any error.

### Security & Corruption Handling
- **Strict stream validation:** Rejects empty (`0 B`), truncated, incomplete, or corrupted streams across `zstd`, `gzip`, `bz2`, `lzma`, and `brotli` with `CorruptedDataError` (zero partial output files leaked).
- **Atomic writes:** Same-directory temporary files with `os.fsync` and `os.replace`, cleaned up automatically on failure.
- **Decompression bomb protection:** `DecompressionGuard` enforces maximum output size (`10 GiB`) and expansion ratio (`500x`).
- **Clean CLI error handling:** Missing files, permission errors, and overwrite conflicts exit cleanly without raw tracebacks.

---

## Installation

```bash
# Core CLI & library (rule-based compression):
pip install dynacompress

# With optional experimental ML dependencies (scikit-learn, joblib, numpy):
pip install "dynacompress[ml]"
```

Or from the release wheel:

```bash
pip install dynacompress-0.1.0-py3-none-any.whl
```

---

## Verification Evidence (`v0.1.0`)

- **Automated Test Suite:** `pytest -v` → **`70 passed`** (`0` failed, `0` skipped).
- **Static Linting:** `ruff check src tests` → **`All checks passed!`** (exit `0`).
- **Independent Acceptance (Phase 21.15):**
  - `49 / 49` 5-codec round-trip, malformed/truncated stream, and concatenated stream checks passed.
  - `12 / 12` dual entry-point CLI checks (`dfc` and `python -m dynacompress`) passed.
  - `27 / 27` ML eligibility, boundary (`10,239`/`10,240`/`10,241` B), binary exclusion, and model failure fallback checks passed.
- **Clean Virtual-Environment Install:** Verified wheel installation, `dfc --help`, `dfc codecs`, `import dynacompress`, and compression round-trip.

---

## Known Limitations & Caveats

- **ML model distribution:** Phase 21.4 `.joblib` models reside in `models/phase21_4/` at the repository root (not bundled inside the wheel). When `--strategy ml-experimental` is invoked without `models/phase21_4/` in the current working directory, `dfc` safely falls back to `rule-based`.
- **ML latency on small files:** Warm ML feature extraction and candidate scoring adds `~21 ms` per file, reducing throughput on small-to-medium files relative to `rule-based`.
- **Encryption:** Envelope encryption (e.g., AES-GCM) is not included in `v0.1.0`.
