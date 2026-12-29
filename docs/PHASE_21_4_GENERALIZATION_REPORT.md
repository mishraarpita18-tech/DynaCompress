# Phase 21.4 — Generalization Report

- **Major improvement over Phase 20.7:** Real-world `>= 10 KB` ratio R² jumped from **`+0.0299`** (72 historical files) to **`+0.3146`** (leave-one-repo-out CV across 5 repos) and **`+0.7440`** on untouched `pallets_flask` (`MAE = 0.0281`, `bias = -0.0019`).
- **Caveat:** `pallets_flask` is Python/text-heavy (single repository). Cross-repository CV across 5 diverse repos (`+0.3146`) is the more conservative generalization estimate.
- **Production default:** **Keep rule-based `strategy.py`** until Phase 21.5 integrates `models/phase21_4/` behind the guarded optimizer and validates real end-to-end latency.
