# Phase 21.4 — Model Comparison (Untouched Test: `pallets_flask`)

Single-pass final evaluation on **90 completely unseen real files** (`1,620` obs; `216` obs `>= 10 KB`):

| Target | Scope | MAE | MedAE | RMSE | R² | Bias |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Compression Ratio (`log1p` bytes) | All (`1,620` obs) | 0.0993 | 0.0387 | 0.2314 | **+0.9058** | +0.0401 |
| Compression Ratio (`log1p` bytes) | `>= 10 KB` (`216` obs) | **0.0281** | **0.0227** | **0.0336** | **+0.7440** | **-0.0019** |
| Compression Speed (`MiB/s`) | All (`1,620` obs) | 0.5829 | 0.3283 | 1.0826 | **+0.7367** | +0.1302 |
| Decompression Speed (`MiB/s`) | All (`1,620` obs) | 0.3602 | 0.1190 | 0.6832 | **+0.6364** | +0.1472 |
| Peak Memory (`log1p` bytes) | All (`1,620` obs) | `0.763 MB` | — | — | **+0.9981** | — |
