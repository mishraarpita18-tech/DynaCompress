# DynaCompress

Smart, cross-platform, content-aware lossless file compression utility written in Python (`v0.1.0` Release Candidate).

By default, DynaCompress uses a deterministic **rule-based strategy** (`strategy.py`) that selects an optimal lossless codec (`zstd`, `brotli`, `gzip`, `bz2`, `lzma`, or `store`) from file magic bytes, MIME/content heuristics, Shannon entropy, and text structure. It supports streaming I/O, parallel Zstandard frame compression, Zstandard dictionary training, frame-aware NDJSON compression, safe tar archiving, SHA-256 manifest verification, and an opt-in experimental ML strategy (`--strategy ml-experimental`).

> **Detailed documentation:** [Technical Documentation Index](../Technical_Documentation/README.md) | [Phase 21.13 Acceptance Briefing](docs/PHASE_21_13_FINAL_BRIEFING.md) | [Phase 21.14 Release Checklist](docs/PHASE_21_14_RELEASE_CHECKLIST.md)

---

## Main Capabilities

- **Content-aware rule-based compression (default):** Automatically selects codec, level, and chunk size across `auto`, `fast`, `balanced`, and `max` modes.
- **Streaming & parallel I/O:** Constant-memory streaming for large files plus multi-threaded independent Zstandard frames (`--parallel --threads N`).
- **Integrity & verification:** Generates `.dfc.json` manifests with SHA-256 digests and byte counts (`dfc verify`).
- **Safe archiving & NDJSON:** Directory tar compression/extraction (`dfc archive`, `dfc extract`) and frame-aware NDJSON/JSONL compression (`dfc ndjson`).
- **Dictionary support:** Train and apply Zstandard dictionaries (`dfc train-dict`, `--dict`) for small, repetitive payloads.
- **Opt-in experimental ML strategy:** Gradient Boosting multi-objective selector (`--strategy ml-experimental`) with strict domain gating, SHA-256 model verification, and automatic rule-based fallback.

---

## Supported Compression Codecs

| Codec | Extension | Backend | Notes |
|---|---|---|---|
| `zstd` | `.zst` | `zstandard>=0.22.0` | Streaming, parallel frames, dictionary support |
| `brotli` | `.br` | `brotli>=1.1.0` | Streaming text compression (used in `max` mode) |
| `gzip` | `.gz` | Python stdlib `gzip` | Streaming + concatenated-member support |
| `bz2` | `.bz2` | Python stdlib `bz2` | Streaming block compression |
| `lzma` | `.xz` | Python stdlib `lzma` | High-ratio archival compression |
| `store` | `.store` | Pass-through | Lossless pass-through for empty or incompressible files |

---

## Installation

Requires **Python 3.10+**.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

# Core CLI & library (rule-based compression):
pip install .

# With optional experimental ML dependencies (scikit-learn, joblib, numpy):
pip install ".[ml]"

# Editable install with development & test tools (pytest, pytest-cov, ruff, build):
pip install -e ".[dev]"
```

You can also install from the built wheel in `dist/`:

```bash
pip install dist/dynacompress-0.1.0-py3-none-any.whl
```

---

## Quick Start & CLI Usage (`dfc`)

The CLI is available as `dfc` (or `python -m dynacompress`).

### Compression & Decompression

```bash
# Inspect file profile and rule-based plan
dfc detect data.csv

# Compress using default rule-based strategy (creates data.csv.zst + .dfc.json)
dfc compress data.csv --mode balanced

# Compress with parallel Zstandard frames
dfc compress large.log --mode auto --parallel --threads 4

# Verify compressed artifact against its .dfc.json manifest
dfc verify data.csv.zst.dfc.json

# Decompress safely
dfc decompress data.csv.zst -o data.restored.csv

# List available codecs
dfc codecs
```

### Archive & Extraction

```bash
# Archive a directory and verify round-trip SHA-256 integrity
dfc archive ./logs_dir -o logs_dir.tar.zst --verify

# Safely extract an archive (blocks path traversal & unsafe links)
dfc extract logs_dir.tar.zst -o ./restored_logs
```

### Dictionary Compression & NDJSON

```bash
# Train a Zstandard dictionary from sample logs
dfc train-dict --glob "*.log" --root ./samples --size 16384 -o logs.dict

# Compress, verify, and decompress using the dictionary
dfc compress app.log --codec zstd --dict logs.dict
dfc verify app.log.zst.dfc.json --dict logs.dict
dfc decompress app.log.zst -o app.restored.log --dict logs.dict

# Frame-aware NDJSON/JSONL compression
dfc ndjson events.ndjson --lines-per-frame 1000
```

---

## Experimental ML Strategy (`--strategy ml-experimental`)

`rule-based` remains the production default. The Phase 21.4 Gradient Boosting optimizer is **opt-in** and guarded by `src/dynacompress/intelligence/eligibility.py`:

```bash
# Read-only diagnostic (does not modify the input file)
dfc inspect-strategy README.md --strategy ml-experimental --mode balanced

# Compress using experimental ML with JSON diagnostics
dfc compress README.md --strategy ml-experimental --mode balanced --ml-diagnostics
```

### Supported Input Formats & Limitations

- **Size threshold:** ML is only eligible for files `>= 10,240 bytes` (10 KiB). Smaller files fall back to `rule-based`.
- **Text allowlist (14 extensions):** `.py`, `.js`, `.html`, `.css`, `.json`, `.csv`, `.md`, `.txt`, `.xml`, `.yaml`, `.yml`, `.toml`, `.ndjson`, `.jsonl`.
- **Binary exclusion:** Binary formats (`.png`, `.jpg`, `.bmp`, `.tif`, `.parquet`, etc.) and unsupported extensions automatically fall back to `rule-based`.
- **Model location:** Phase 21.4 models (`models/phase21_4/`) reside at the repository root and are verified by SHA-256 before loading (with automatic repository-root fallback when `dfc` is invoked from another working directory). If `models/phase21_4/` is unavailable (e.g., standalone wheel install without repo assets), `dfc` safely falls back to `rule-based`.
- **Latency trade-off:** Warm ML feature extraction + 18-candidate prediction adds `~21 ms` per file, which reduces effective throughput on small-to-medium files compared to `rule-based`.

---

## Security & Safety Features

- **Atomic writes:** Same-directory temporary files with `os.fsync` and atomic `os.replace`, automatically cleaned up on any error.
- **Overwrite protection:** Refuses to overwrite existing files unless `--overwrite` is explicitly passed.
- **Strict stream validation:** Rejects empty (`0 B`), truncated, incomplete, or corrupted streams across `zstd`, `gzip`, `bz2`, `lzma`, and `brotli` with `CorruptedDataError`.
- **Decompression bomb protection:** `DecompressionGuard` enforces maximum output size (`10 GiB`) and expansion ratio (`500x`).
- **Safe tar extraction:** Blocks zip-slip path traversal (`..`), absolute paths, symlinks, hardlinks, and device/FIFO entries.
- **Manifest & dictionary integrity:** SHA-256 verification for compressed payloads and Zstandard dictionaries.

*Note: Envelope encryption (e.g., AES-GCM) is not implemented in `v0.1.0`.*

---

## Testing & Linting

```bash
# Run the full test suite (74 tests)
pytest -v

# Run tests with coverage
pytest --cov=dynacompress --cov-report=term-missing

# Run linter
ruff check src tests
```

---

## Project Structure

```text
DynaCompress/
├── .github/workflows/       # CI (lint + multi-OS/Python matrix) and Release workflows
├── datasets/                # Benchmark corpora, manifests, and training splits (Phases 17–21.8)
├── dist/                    # Built wheel and source distribution (0.1.0)
├── docs/                    # Phase audit, validation, and release-readiness briefings
├── models/                  # Trained Phase 21.4 GBDT models & SHA-256 evaluation metadata
├── src/dynacompress/        # Core compression engine, codecs, CLI, security, and intelligence
│   └── intelligence/        # Feature extraction, eligibility gating, ML predictor, optimizer
├── tests/                   # 74 automated unit, integration, and security tests
├── pyproject.toml           # PEP 621 packaging, dependencies, pytest & ruff config
└── README.md
```

---

## Documentation Links

- [Technical Documentation Index](../Technical_Documentation/README.md)
- [System Architecture](../Technical_Documentation/02_system_architecture.md)
- [Modules & Working](../Technical_Documentation/05_modules_and_working.md)
- [Execution Log](../Technical_Documentation/08_execution_log.md)
- [Phase 21.11 Validation Reports](docs/PHASE_21_11_FINAL_BRIEFING.md)
- [Phase 21.12 Stream Validation & Build Briefing](docs/PHASE_21_12_FINAL_BRIEFING.md)
- [Phase 21.13 Independent Acceptance Briefing](docs/PHASE_21_13_FINAL_BRIEFING.md)
- [Phase 21.14 Release Checklist](docs/PHASE_21_14_RELEASE_CHECKLIST.md)

## License

MIT
