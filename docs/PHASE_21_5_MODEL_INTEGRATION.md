# Phase 21.5 — Model Integration Report

- Integrated `models/phase21_4/gradient_boosting_{log1p_bytes,comp_speed,decomp_speed,log1p_memory}.joblib` into `src/dynacompress/cli.py` (`_load_phase21_4_models()` + `_resolve_ml_experimental()`).
- Verifies SHA-256 checksums against `models/phase21_4/phase21_4_evaluation.json` before `joblib.load()`.
- In-process cache (`_PHASE21_4_CACHE`) avoids reloading across warm calls.
- Zero silent substitution of older Phase 19/20 models.
