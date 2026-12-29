# Phase 21.14 — Release Preparation Checklist

**Project:** DynaCompress (`v0.1.0`)  
**Date:** 2026-12-29  
**Target:** Final independent acceptance in Phase 21.15 (do not claim `v1.0.0` approval prematurely).

---

## 1. Release Readiness Checklist

| Category | Item | Status | Evidence |
|---|---|---|---|
| **Code & Integrity** | Rule-based `strategy.py` preserved as default | **READY** | `cli.py` default `--strategy rule-based` |
| **Code & Integrity** | ML opt-in (`--strategy ml-experimental`), `>= 10,240 B`, 14 extensions | **READY** | `src/dynacompress/intelligence/eligibility.py` |
| **Code & Integrity** | Strict Zstd & Gzip stream validation (empty/truncated/corrupted) | **READY** | `src/dynacompress/codecs.py` + `tests/test_phase21_12_stream_validation.py` |
| **Preservation** | Phase 21.4 `.joblib` models & SHA-256 checksums untouched | **READY** | Verified in `docs/PHASE_21_13_PRESERVATION_AUDIT.md` |
| **Preservation** | Historical datasets, manifests, and reports (Phases 17–21.13) intact | **READY** | Verified in `docs/PHASE_21_13_PRESERVATION_AUDIT.md` |
| **Testing** | Full automated test suite passes (`pytest -v`) | **READY** | `70 passed` (`0` failed, `0` skipped) |
| **Linting** | Ruff static checks pass (`ruff check src tests`) | **READY** | `All checks passed!` (exit `0`) |
| **Packaging** | `pyproject.toml` runtime & `[ml]`/`[dev]` optional dependencies accurate | **READY** | `pyproject.toml` + `docs/PHASE_21_12_PACKAGING_AUDIT.md` |
| **Packaging** | Fresh wheel & sdist built and clean-venv verified | **READY** | `dist/dynacompress-0.1.0-py3-none-any.whl` (`57,774 B`), `.tar.gz` (`63,487 B`) |
| **CI/CD** | GitHub Actions `ci.yml` and `release.yml` configured | **READY** | `.github/workflows/ci.yml`, `.github/workflows/release.yml` |
| **Documentation** | `README.md` audited and updated (CLI flags, ML limits, install, security) | **READY** | `README.md` |
| **Documentation** | Execution log & Phase 21.14 briefing up to date | **READY** | `Technical_Documentation/08_execution_log.md`, `docs/PHASE_21_14_FINAL_BRIEFING.md` |

---

## 2. Known Release Notes & Operational Boundaries

1. **Package version:** Kept at `0.1.0` pending final Phase 21.15 acceptance sign-off.
2. **ML model distribution:** `models/phase21_4/` is stored at the repository root (not bundled inside the wheel); `dfc --strategy ml-experimental` falls back safely to `rule-based` when `models/phase21_4/` is absent from the working directory.
3. **Encryption:** Envelope encryption is not included in `v0.1.0`.
