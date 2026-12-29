# Phase 21.13 — Preservation Audit

**Date:** 2026-12-29  
**Pre-Testing Baseline:** Phase 21.12 (`70 passed`, `ruff check` exit `0`, Classification: `A. RELEASE-CANDIDATE READY`)

---

## 1. Verified Preserved Artifacts

| Artifact | Verification | Result |
|---|---|---|
| `models/phase21_4/gradient_boosting_log1p_bytes.joblib` | SHA-256 (`2f0d25755f5abf61...`, `216,152 B`) | **MATCH** |
| `models/phase21_4/gradient_boosting_comp_speed.joblib` | SHA-256 (`a4d01518c727753b...`, `215,528 B`) | **MATCH** |
| `models/phase21_4/gradient_boosting_decomp_speed.joblib` | SHA-256 (`4538e7867b11162b...`, `214,696 B`) | **MATCH** |
| `models/phase21_4/gradient_boosting_log1p_memory.joblib` | SHA-256 (`e99668a5ecc89393...`, `210,744 B`) | **MATCH** |
| `datasets/metadata/canonical_index.json` | Exists (`15,261 B`) | **INTACT** |
| `datasets/metadata/phase21_1_manifest.json` | Exists (`323,656 B`) | **INTACT** |
| `datasets/metadata/phase21_6_manifest.json` | Exists (`52,286 B`) | **INTACT** |
| `datasets/metadata/phase21_7_manifest.json` | Exists (`38,339 B`) | **INTACT** |
| `datasets/metadata/phase21_8_manifest.json` | Exists (`44,032 B`) | **INTACT** |
| `models/phase21_9/feature_schema.json` | Exists (`2,947 B`) | **INTACT** |

---

## 2. Production Defaults & Eligibility Preserved

- Default compression strategy in `cli.py` and `strategy.py`: `rule-based`.
- Experimental ML strategy: opt-in only via `--strategy ml-experimental`.
- Eligibility gate (`eligibility.py`): `ML_MIN_FILE_SIZE_BYTES = 10_240`, 14-extension text allowlist, binary exclusion, 26-feature schema, and safe rule-based fallback.
- No files were modified during Phase 21.13 inspection.
