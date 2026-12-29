# Phase 21.6 — Production Readiness Decision

**Decision:** **Option B (Recommended for Opt-In Domain Enablement) — keep `strategy.py` as default for now until approved.**
- Independent zero-retrain validation across **5 fresh unseen repositories (`30` files, `540` obs)** replicated the Phase 21.5 win:
  - **`R² = +0.6999`** (`MAE = 0.0342`) for compression ratio
  - **`R² = +0.6345`** for compression speed
  - **`ml_balanced` strictly dominated `rule_balanced`** (`-2.2%` ratio, **`+41.4%` compress speed**, **`+10.1%` decompress speed**)
  - Cold load **`302.33 ms`**, warm prediction **`13.77 ms`/file**
- **Current default:** `strategy.py` remains unchanged per Phase 21.6 preservation rule; ML is ready for opt-in use on text/source/web files `>= 10 KB`.
