# Phase 20.4 — Production Readiness Assessment

**Date:** 2026-12-29  
**Decision:** **Option A — Keep ML experimental and opt-in.** Rule-based `strategy.py` remains the default production strategy.

## Evidence Summary

- **Reliability & fallback:** Strong (`52 passed`, `ruff` exit `0`, mandatory fallback on `< 10 KB`, missing model, invalid/low-confidence prediction, or runtime error).
- **Integrity verification:** Strong (SHA-256 round-trip verification unchanged).
- **Why NOT B or C yet:**
  1. Uncertainty threshold (`0.25`) is provisional and not yet calibrated across a multi-corpus validation sweep.
  2. `cli.py` currently wires `MLStrategyPredictor` (`rf_codec_family.joblib`) instead of the regression `select_optimal_candidate_guarded()`.
  3. Total evaluated dataset remains small (`108` files, of which `36` are synthetic).
