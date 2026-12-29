# Phase 21.5 — Controlled Benchmark Report (`pallets_flask` `>= 10 KB`, 12 Real Files)

Raw JSON: [`../models/phase21_4/phase21_5_benchmark.json`](../models/phase21_4/phase21_5_benchmark.json).

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) | Peak Mem (MB) | Fallbacks | Codecs |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `rule_fast` | 0.2762 | 6.23 | 3.03 | 1.40 | 0 | `zstd`: 12 |
| **`ml_fast`** | 0.2888 | **8.33** *(+33.7%)* | 3.00 | 2.09 | 0 | `gzip`: 8, `zstd`: 4 |
| `rule_balanced` | 0.2593 | 4.87 | 3.05 | 1.40 | 0 | `zstd`: 12 |
| **`ml_balanced`** | **0.2539** *(−2.1%)* | **5.83** *(+19.7%)* | **3.12** *(+2.3%)* | 1.76 | 0 | `brotli`: 7, `gzip`: 5 |
| `rule_max` | **0.2426** | 1.95 | 2.67 | 1.29 | 0 | `brotli`: 12 |
| **`ml_max`** | 0.2453 | **4.56** *(2.34×)* | **3.10** *(+16.1%)* | 1.38 | 0 | `brotli`: 11, `gzip`: 1 |

**Key result:** On the 12 unseen real `pallets_flask` files `>= 10 KB`, **`ml_balanced` strictly dominates `rule_balanced` on ratio, compress speed, AND decompress speed simultaneously.**
