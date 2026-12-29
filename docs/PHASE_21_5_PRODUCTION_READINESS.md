# Phase 21.5 — Production Readiness Assessment

**Decision:** **Option A — Retain ML as experimental and opt-in** (pending multi-repo test expansion beyond single-repo `pallets_flask`), with strong evidence supporting future Option B (opt-in domain enablement):
- `ml_balanced` strictly beat `rule_balanced` on **ratio, compress speed, and decompress speed** on 12 unseen real `pallets_flask` files.
- Warm inference overhead is only **`21.04 ms`/file**; cold CLI startup load (`2.83 s`) remains the main operational reason to keep CLI default as rule-based `strategy.py`.
