# DynaCompress — Phase 19 ML Evaluation Summary

Machine-readable full metrics: [`../models/evaluation/phase19_evaluation.json`](../models/evaluation/phase19_evaluation.json).

| Model | Val Macro F1 | Test Accuracy | Test Macro F1 | Mean Ratio | Comp (MiB/s) | Decomp (MiB/s) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Random Forest | *(tuned on val)* | 0.267 | 0.102 | 0.4356 | 120.06 | 121.60 |
| Gradient Boosting | *(tuned on val)* | 0.200 | 0.066 | 0.4234 | 105.06 | 137.97 |
| Rule-Based (`strategy.py`) | — | 0.000 | 0.000 | **0.3838** | 53.78 | 133.71 |
| Oracle Upper Bound | — | 1.000 | 1.000 | 0.4072 | 160.33 | 150.48 |

## Key Takeaway

Both ML baselines trade compression ratio (+0.04 to +0.05 worse ratio than `zstd:6`) for higher compression speed (2.0×–2.2× faster than `zstd:6`) because they frequently predict `zstd:1`/`zstd:3`. Coarse codec-family prediction or per-codec `(ratio, speed)` regression on a larger corpus is recommended before production integration.
