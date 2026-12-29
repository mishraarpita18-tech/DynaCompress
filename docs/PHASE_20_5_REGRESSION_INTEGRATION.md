# Phase 20.5 — Regression Optimizer Integration

- Connected Phase 20.1 regression models (`extra_trees_log1p_bytes.joblib`, `extra_trees_comp_speed.joblib`, `extra_trees_decomp_speed.joblib`) directly into `cli.py:_resolve_ml_experimental()`.
- Mapped `--mode fast|balanced|max` → `FAST`/`BALANCED`/`MAX` (`auto` → `BALANCED`).
- Enforces `file_size >= 10,000` B domain guard, hard constraints, deterministic `(codec, level)` tie-breaking, and mandatory rule-based fallback.
- Reuses `compress_file()` verbatim with unchanged SHA-256 verification.
