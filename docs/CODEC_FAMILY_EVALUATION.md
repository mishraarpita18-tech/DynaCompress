# Phase 19.1 — Codec-Family Evaluation

Full machine-readable metrics: [`../models/phase19_1/phase19_1_evaluation.json`](../models/phase19_1/phase19_1_evaluation.json).

| Model | Codec-Family Accuracy | Macro F1 |
| :--- | ---: | ---: |
| `random_forest_family` | **0.533** | **0.319** |
| `gradient_boosting_family` | 0.467 | 0.248 |
| `rule_based_family` (`zstd`) | **0.733** | 0.176 |
| `orig_9class_rf_as_family` | 0.333 | 0.189 |
| `orig_9class_gb_as_family` | 0.400 | 0.176 |

Coarse-grained family prediction substantially improves macro F1 over both the original 9-class models and the single-family (`zstd`-only) rule-based baseline.
