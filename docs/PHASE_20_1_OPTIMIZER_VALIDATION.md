# Phase 20.1 — Optimizer Validation (15 Held-Out Real Files)

Zero synthetic files were included in this test set (`silesia` ≤ 15 MB [8] + `snappy_testdata` [7]).

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) | Mean Peak Mem (MB) |
| :--- | ---: | ---: | ---: | ---: |
| `rule_based_zstd6` | 0.3838 | 53.78 | 133.71 | 2.02 |
| `phase20_1_optimizer_FAST` | 0.4340 | **175.57** *(3.26×)* | **158.25** | 2.02 |
| `phase20_1_optimizer_BALANCED` | 0.4319 | **172.84** *(3.21×)* | **157.65** | **2.01** |
| `phase20_1_optimizer_MAX` | **0.3405** *(−11.3%)* | 7.71 | 38.25 | 65.68 |
| `balanced_oracle` | 0.4072 | 160.33 | 150.48 | 8.38 |

## Mathematical Objective Functions (`optimizer.py`)

For normalized scores $r_i \in [0,1]$ (higher = smaller ratio), $c_i \in [0,1]$ (higher = faster compress), and $d_i \in [0,1]$ (higher = faster decompress):

- **`FAST`:** $U = 0.10\,r_i + 0.70\,c_i + 0.20\,d_i$
- **`BALANCED`:** $U = 0.50\,r_i + 0.35\,c_i + 0.15\,d_i$
- **`MAX`:** $U = 0.85\,r_i + 0.10\,c_i + 0.05\,d_i$
