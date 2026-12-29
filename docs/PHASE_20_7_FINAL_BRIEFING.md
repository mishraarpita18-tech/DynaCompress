# Phase 20.7 — Final Execution Briefing

**Date:** 2026-12-29  
**Production Default:** **Rule-based `strategy.py`** (ML remains experimental and opt-in).

## Key Scientific Findings

1. **Real vs Synthetic Gap Exposed:** On leakage-free OOF predictions (`>= 10 KB`), `R² = +0.4421` overall masks **`R² = +0.0299` on real files** vs **`R² = +0.5741` on synthetic files**.
2. **Ensemble Disagreement Works as a Filter (Not a Probability):** Pearson correlation **`r = +0.4909`** against actual absolute error. At `DEFAULT_MAX_UNCERTAINTY = 0.25`, **`28.9%`** of predictions are accepted with **`MAE = 0.0022`** (`RMSE = 0.0079`), while **`71.1%`** safely fall back to rule-based `strategy.py`.
3. **Decision:** Keep ML experimental and opt-in (`--strategy ml-experimental`); prioritize acquiring **real-world** modern corpora (hundreds of independent JSON/CSV/NDJSON/Parquet/source/log files) before promoting ML to production.
