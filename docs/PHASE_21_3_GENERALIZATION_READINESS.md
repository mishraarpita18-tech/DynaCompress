# Phase 21.3 — Generalization Readiness

- **Ready for Phase 21.4 ML training & true out-of-fold uncertainty calibration** on real-world data (`527` independent real files, `9,486` verified `full_18` observations; `121` files `>= 10 KB`).
- **Caveat:** `val` (`twbs_bootstrap`) and `test` (`pallets_flask`) each contain a single repository. Use multi-repo `GroupKFold` alongside the held-out repo split to avoid format-skew bias.
- **No model training performed in Phase 21.3; `strategy.py` remains the production default.**
