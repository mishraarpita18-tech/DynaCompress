# Phase 21.6 — Controlled End-to-End Benchmark (5 Unseen Repos, 30 Files)

Raw JSON: [`../models/phase21_6/phase21_6_evaluation.json`](../models/phase21_6/phase21_6_evaluation.json).

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) |
| :--- | ---: | ---: | ---: |
| `rule_fast` | 0.2874 | 8.25 | 1.38 |
| **`ml_fast`** | 0.2951 | **11.31** *(+37.1%)* | **1.40** |
| `rule_balanced` | 0.2715 | 5.73 | 1.29 |
| **`ml_balanced`** | **0.2656** *(−2.2%)* | **8.10** *(+41.4%)* | **1.42** *(+10.1%)* |
| `rule_max` | **0.2523** | 2.22 | 1.56 |
| **`ml_max`** | 0.2557 | **5.95** *(2.68×)* | 1.25 |

**`ml_balanced` strictly dominated `rule_balanced` on ratio, compression speed, AND decompression speed across 5 completely unseen repositories.**
