# Phase 21.12 — Preservation Audit

**Date:** 2026-12-29  
**Pre-Modification Baseline:** Phase 21.11 (`62 passed`, `ruff check` exit `0`, Classification: `B. CONDITIONALLY READY`)

---

## 1. Inspected Baseline Artifacts

1. **Project structure & historical artifacts:** `datasets/`, `models/phase21_4/`, `docs/PHASE_17`–`PHASE_21_11_*`, and `Technical_Documentation/08_execution_log.md` verified intact.
2. **Core codec & test files:** `src/dynacompress/codecs.py` and `tests/test_codecs.py` inspected.
3. **Packaging & distribution files:** `pyproject.toml`, `src/dynacompress/intelligence/__init__.py`, and `dist/dynacompress-0.1.0.{whl,tar.gz}` (`25,038 B` / `26,560 B`, dated `2026-12-29 16:10–16:11`) inspected.

---

## 2. Preservation Commitments

- **Preserved untouched:**
  - All Phase 17–21.10 datasets and canonical/benchmark manifests.
  - All Phase 21.4 trained `.joblib` models and `phase21_4_evaluation.json` SHA-256 checksums (zero retraining, zero weight changes).
  - `src/dynacompress/strategy.py` (`rule-based` remains default production strategy; ML remains opt-in via `--strategy ml-experimental`).
  - All historical evaluation reports (`PHASE_17` through `PHASE_21_11`).
- **Authorized minimal changes for Phase 21.12:**
  - `src/dynacompress/codecs.py`: Fix `ZstdCodec.decompress_stream()` and `GzipCodec.decompress_stream()` to reject empty and truncated/incomplete streams with `CorruptedDataError`.
  - `tests/test_phase21_12_stream_validation.py`: Add comprehensive Zstd & Gzip stream validation tests.
  - `pyproject.toml`: Audit and declare `[project.optional-dependencies] ml` if appropriate, without altering version constraints unnecessarily.
  - `dist/`: Rebuild `dynacompress-0.1.0` wheel and sdist if build dependencies are available locally; otherwise document environmental limitations honestly.
