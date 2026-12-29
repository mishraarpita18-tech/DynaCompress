# DynaCompress — Phase 21.15 Final Independent Acceptance & Release Sign-Off

**Date:** 2026-12-29  
**Package:** `dynacompress` `0.1.0` (`dist/dynacompress-0.1.0-py3-none-any.whl`, `dist/dynacompress-0.1.0.tar.gz`)  
**Sign-Off Verdict:** **APPROVED FOR RELEASE (v0.1.0)** — All independent functional, CLI, ML safety, regression, lint, and packaging checks passed with zero defects.

---

## 1. Preservation Verification

- Workspace is not a Git repository; verified `dist/dynacompress-0.1.0-py3-none-any.whl` (`57,774 B`) and `dist/dynacompress-0.1.0.tar.gz` (`63,487 B`) intact.
- Preserved all Phase 17–21.14 datasets, historical reports, Phase 21.4 trained models & SHA-256 checksums, `strategy.py` rule-based default, and `ml-experimental` opt-in gating (`>= 10,240 B`, 14 text extensions).
- Zero source, model, dataset, or version changes were needed or made in Phase 21.15.

---

## 2. Independent Functional Acceptance (`49 / 49 PASS`)

| Codec | Round-Trips (`empty`, `small`, `text`, `binary`, `large ~2.2 MiB`) | Malformed Streams (`0 B`, `trunc_hdr`, `trunc_mid`, `corrupt_mid`) | Concatenated Streams | Status |
|---|---|---|---|---|
| `zstd` | `5 / 5` SHA-256 match | `4 / 4` `CorruptedDataError` (`0` leaked) | `1 / 1` SHA-256 match | **PASS** |
| `gzip` | `5 / 5` SHA-256 match | `4 / 4` `CorruptedDataError` (`0` leaked) | `1 / 1` SHA-256 match | **PASS** |
| `bz2` | `5 / 5` SHA-256 match | `4 / 4` `CorruptedDataError` (`0` leaked) | `1 / 1` SHA-256 match | **PASS** |
| `lzma` | `5 / 5` SHA-256 match | `4 / 4` `CorruptedDataError` (`0` leaked) | `1 / 1` SHA-256 match | **PASS** |
| `brotli` | `5 / 5` SHA-256 match | `4 / 4` `CorruptedDataError` (`0` leaked) | N/A | **PASS** |

---

## 3. Dual Entry-Point CLI Acceptance (`12 / 12 PASS`)

Both `dfc` (`dfc.exe`) and `python -m dynacompress` were tested independently and produced identical behavior:

| Workflow / Check | `dfc` | `python -m dynacompress` |
|---|---|---|
| `--help`, `--version` (`dynacompress 0.1.0`), `codecs` | **PASS** | **PASS** |
| `compress --parallel --threads 2` + `verify` + `decompress` + `--overwrite` protection | **PASS** | **PASS** |
| `archive --verify` + `extract` | **PASS** | **PASS** |
| `train-dict` + `compress --dict` + `verify --dict` + `decompress --dict` | **PASS** | **PASS** |
| `ndjson --lines-per-frame 300` + `decompress` | **PASS** | **PASS** |
| Invalid arg (`exit 2`), missing file (`exit 1`), permission error (`exit 1`, no traceback) | **PASS** | **PASS** |

---

## 4. ML Eligibility & Fallback Acceptance (`27 / 27 PASS`)

- **14 approved text extensions:** `14 / 14` eligible at `>= 10,240 B`.
- **Size boundaries:** `10,239 B` (`fallback`), `10,240 B` (`eligible`), `10,241 B` (`eligible`).
- **Exclusions & default:** Binary `.png` excluded, unsupported `.bin` excluded, `rule-based` default verified (`fallback_required=False`).
- **Failure modes (`6 / 6` safe fallback):** Missing model dir, corrupted `.joblib` with matching SHA-256, SHA-256 mismatch, wrong feature dimensions (`10 != 26`), `NaN`/`Inf` predictions & features, and model load exception.
- **Read-only diagnostic:** `dfc inspect-strategy` verified read-only (identical SHA-256 and `mtime_ns`).

---

## 5. Final Automated Regression & Lint

- **`pytest -v`:** **`70 passed`** (`0` failed, `0` skipped)
- **`ruff check src tests`:** **`All checks passed!`** (exit `0`)

---

## 6. Release Sign-Off

**Signed Off:** Phase 21.15 Independent Acceptance Complete — **DynaCompress `v0.1.0` is APPROVED FOR RELEASE** (no PyPI publish or public GitHub release executed per scope rules).
