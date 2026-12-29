# Phase 20.6 — Runtime Overhead Analysis

**Actual Measured Timing (Windows, Python 3.14.6, `models/phase20_1/`):**

| Stage | Measured Time |
| :--- | ---: |
| Cold model loading (3 `ExtraTreesRegressor` joblib files) | **`2,732.97 ms`** (~2.73 s) |
| Per-observation inference + tree disagreement (`18.23 ms` × 18 configs) | **`~328.14 ms`** |
| **Total stateless CLI ML overhead per file** | **`~3,061 ms`** (~3.06 s) |

**Economic implication:** For stateless single-file CLI invocations, ML selection only becomes overhead-neutral on **very large multi-hundred-MB files** or archival `MAX` runs (`lzma`/`bz2`). For typical files (`10 KB – 10 MB`), rule-based `strategy.py` is vastly faster end-to-end unless models are kept warm in a persistent daemon/service or replaced with lightweight models.
