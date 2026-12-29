# Phase 20.6 — Production Readiness Decision

**Decision:** **Option A — Retain experimental ML (`strategy.py` remains default).**

## Evidence

1. **Cold CLI ML overhead is ~3.06 s/file** (`2.73 s` joblib load + `0.33 s` inference across 18 configs), far exceeding typical compression times on small/medium files.
2. **Uncertainty calibration** on `models/phase20_1` requires true out-of-fold validation predictions (`phase18_val.jsonl` was in-sample for the saved model).
3. **Corpus size (`108` independent files)** remains too small for broad production generalization.
