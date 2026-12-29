# DynaCompress — Phase 21.10 CLI Integration Report

**Date:** 2026-12-30
**Module:** `src/dynacompress/cli.py`
**Status:** **COMPLETED**

---

## 1. CLI Integration Summary

| Component | Behavior | Status |
|---|---|---|
| Default `compress` strategy | Uses `choose_strategy()` (rule-based); ML is never invoked unless `--strategy ml-experimental` is passed. | **COMPLETED** |
| `_load_phase21_4_models()` | Delegates to `eligibility.load_verified_phase21_4_models()`. | **COMPLETED** |
| `_resolve_ml_experimental()` | Calls `evaluate_ml_eligibility()` and `validate_feature_row()`; falls back to `(None, None, diag)` on any ineligibility, invalid feature row, or exception. | **COMPLETED** |
| `dfc inspect-strategy <path>` | Read-only diagnostic command returning JSON with `ml_eligible`, `eligibility_reason`, `model_integrity_ok`, `schema_ok`, `selected_codec`, `selected_level`, `prediction_available`, and `used_fallback`. | **COMPLETED** |

---

## 2. Test Evidence

- `test_cli_inspect_strategy_read_only` (`tests/test_phase21_10_eligibility.py`): verifies read-only behavior on `.png` input, `ml_eligible is False`, `used_fallback is True`, `selected_strategy == "rule-based"`, and unchanged file bytes — **PASSED**.
- `test_model_discovery_from_outside_repo_cwd` (`tests/test_phase21_10_eligibility.py`): verifies `evaluate_ml_eligibility()` and `dfc inspect-strategy` discover `models/phase21_4` when invoked from outside the repository directory — **PASSED**.
- `tests/test_cli.py` (3 tests) and `tests/test_cli_ml_experimental.py` (2 tests) — **PASSED**.

---

## 3. Limitations

- When `dynacompress` is installed as a standalone wheel without a `models/phase21_4` directory in CWD or the package tree, ML resolution safely falls back to rule-based compression.
