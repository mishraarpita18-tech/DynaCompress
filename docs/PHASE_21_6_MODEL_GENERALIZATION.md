# Phase 21.6 — Model Generalization Report (Zero Retraining)

Evaluated existing `models/phase21_4/` Gradient Boosting models on **`30` fresh unseen files (`540` verified obs)** sampled equally across the 5 new repositories (`6` files/repo):

| Target | MAE | RMSE | R² |
| :--- | ---: | ---: | ---: |
| Compression Ratio (`log1p` bytes) | **`0.0342`** | **`0.0446`** | **`+0.6999`** |
| Compression Speed (`MiB/s`) | **`2.389`** | — | **`+0.6345`** |
