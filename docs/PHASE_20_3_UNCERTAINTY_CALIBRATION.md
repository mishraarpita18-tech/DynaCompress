# Phase 20.3 — Validation-Only Uncertainty Calibration

**Status:** **PROVISIONAL** (uses Phase 18 validation split only; **held-out test set untouched**).

- Operating domain enforced in CLI & guarded optimizer: **`file_size >= 10_000` B** (files `< 10 KB` always fall back to rule-based `strategy.py`).
- Provisional `DEFAULT_MAX_UNCERTAINTY = 0.25` in `optimizer.py` remains experimental and opt-in; a full residual-versus-disagreement curve across a larger real-world validation corpus is recommended before promoting any threshold to production.
