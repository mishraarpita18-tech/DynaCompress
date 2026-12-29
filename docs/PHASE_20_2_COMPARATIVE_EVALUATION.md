# Phase 20.2 — Comparative Evaluation (15 Held-Out Real Files)

**Test Set:** `silesia` (≤ 15 MB, 8 files) + `snappy_testdata` (7 files) — zero synthetic files, zero tuning on test set.  
All numbers below come directly from existing verified artifacts (`models/evaluation/phase19_evaluation.json`, `models/phase19_1/phase19_1_evaluation.json`, `models/phase20_1/phase20_1_evaluation.json`).

| Strategy | Source Type | Mean Ratio | Comp (MiB/s) | Decomp (MiB/s) | Peak Mem (MB) |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `rule_based_zstd6` (`strategy.py`) | Historical benchmark lookup | **0.3838** | 53.78 | 133.71 | 2.02 |
| Phase 19 Random Forest (9-class) | Historical benchmark lookup | 0.4356 | 120.06 | 121.60 | — |
| Phase 19 Gradient Boosting (9-class) | Historical benchmark lookup | 0.4234 | 105.06 | 137.97 | — |
| Phase 19.1 `hierarchical_rf` | Historical benchmark lookup | 0.4147 | 127.12 | 104.92 | — |
| Phase 20.1 `optimizer_FAST` | Historical benchmark lookup | 0.4340 | **175.57** | **158.25** | 2.02 |
| Phase 20.1 `optimizer_BALANCED` | Historical benchmark lookup | 0.4319 | **172.84** | **157.65** | **2.01** |
| Phase 20.1 `optimizer_MAX` | Historical benchmark lookup | **0.3405** | 7.71 | 38.25 | 65.68 |
| `balanced_oracle` *(upper bound)* | Oracle upper bound | 0.4072 | 160.33 | 150.48 | 8.38 |
| `min_ratio_oracle` *(upper bound)* | Oracle upper bound | 0.3295 | 9.96 | 22.90 | 58.67 |

*Note: `—` indicates peak memory was not tabulated in the Phase 19/19.1 JSON summary. All underlying `full_18` observations passed SHA-256 round-trip verification.*
