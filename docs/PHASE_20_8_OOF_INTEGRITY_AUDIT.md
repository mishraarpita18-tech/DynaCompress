# Phase 20.8 — Independent OOF Integrity Audit

**Date:** 2026-12-29  
**Leakage Checks Passed:**
- `assert set(g_sha[tr]).isdisjoint(set(g_sha[te]))` → **PASS**
- `assert np.all(seen_counts == 1)` (every observation gets exactly 1 OOF prediction) → **PASS**

## Why Accepted MAE Appeared So Low (`0.0001`–`0.0022`)

| Threshold | Accepted (All / 1,368) | All MAE | **Real Accepted** | **Real MAE** | **Synthetic Accepted** | **Synthetic MAE** |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.05` | 172 | 0.0001 | **0** | — | 172 | 0.0001 |
| `0.10` | 294 | 0.0001 | **0** | — | 294 | 0.0001 |
| `0.15` | 350 | 0.0002 | 3 | 0.0001 | 347 | 0.0002 |
| `0.20` | 366 | 0.0002 | 3 | 0.0001 | 363 | 0.0002 |
| **`0.25`** | 396 | 0.0022 | **31** | **0.0259** | **365 (92.2%)** | 0.0002 |
| `0.30` | 423 | 0.0029 | 52 | 0.0221 | 371 (87.7%) | 0.0002 |
| `0.40` | 478 | 0.0050 | **98** | **0.0238** | **380 (79.5%)** | 0.0002 |

## Conclusion

- **Zero code/fold leakage exists** in Phase 20.7.
- The exceptionally low combined accepted MAE (`0.0001`–`0.0022`) was caused by **template-level similarity across `synthetic_modern_v1` size variants** (4 KB / 40 KB / 200 KB), which made synthetic predictions trivially easy across SHA-256 folds.
- On **real files only**, ensemble disagreement still works usefully as a conservative error filter (**`MAE = 0.0238–0.0259`** vs overall real MAE), but **low coverage** (`31`–`98` real obs accepted out of `1,368`).
- **Rule-based `strategy.py` remains the default production strategy.**
