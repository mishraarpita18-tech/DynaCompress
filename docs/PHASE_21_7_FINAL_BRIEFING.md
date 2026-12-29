# Phase 21.7 — Final Execution Briefing

**Date:** 2026-12-29  
**Decision:** **Option B — Ready for opt-in domain enablement (`>= 10 KB` JSON/CSV/text/source via `--strategy ml-experimental`); `strategy.py` remains the default production strategy.**

## 1. Cross-Format Acquisition (`datasets/metadata/phase21_7_manifest.json`)

- **Acquired:** **`85` new unique real-world files `>= 10 KB`** (`1` duplicate rejected, `0` failed repos) from 5 fresh OSI-licensed repositories:
  - `plotly_datasets` (MIT): `30`
  - `json_schema_test_suite` (MIT): `25`
  - `seaborn_data` (BSD-3-Clause): `17`
  - `mdn_data` (CC0-1.0): `10`
  - `apache_arrow_testing` (Apache-2.0): `3`
- Zero SHA-256 overlap with Phase 18, Phase 21.1, or Phase 21.6.

## 2. Zero-Retrain Cross-Format Generalization (`27` Files / `486` Verified Obs)

Raw JSON: [`../models/phase21_7/phase21_7_evaluation.json`](../models/phase21_7/phase21_7_evaluation.json)

| Segment | `n_obs` | Ratio MAE | Ratio MedAE | Ratio R² |
| :--- | ---: | ---: | ---: | ---: |
| **Overall** | 486 | **0.0446** | **0.0315** | **`+0.8735`** |
| **`.csv`** | 252 | **0.0616** | **0.0460** | **`+0.7503`** |
| **`.json`** | 216 | **0.0245** | **0.0209** | **`+0.6953`** |
| `.md` *(1 file — insufficient)* | 18 | 0.0492 | 0.0490 | -1.3483 |

- Compression speed overall: **`R² = +0.5418`**, `MAE = 6.167 MiB/s`.
- Runtime overhead: cold load **`317.32 ms`**, warm prediction **`15.01 ms`/file**.

## 3. Controlled End-to-End Comparison (ML vs Rule-Based)

| Strategy | Mean Ratio | Mean Comp (MiB/s) | Mean Decomp (MiB/s) |
| :--- | ---: | ---: | ---: |
| `rule_fast` | 0.2889 | 23.20 | 5.57 |
| **`ml_fast`** | 0.3177 | **27.93** *(+20.4%)* | 4.37 |
| `rule_balanced` | **0.2749** | 12.82 | 5.36 |
| **`ml_balanced`** | 0.2796 | **19.11** *(+49.1%)* | 4.36 |
| `rule_max` | **0.2678** | 4.84 | 5.88 |
| **`ml_max`** | 0.2704 | **10.36** *(2.14×)* | 4.13 |

- **Paired 95% bootstrap CI (`ml_balanced - rule_balanced`):**
  - Compression ratio diff: **`[+0.0001, +0.0099]`** (rule-based slightly smaller by ~0.5%)
  - Compression speed diff: **`[+2.4604, +10.9875]` MiB/s** (statistically significant speed gain for ML)

## 4. Remaining Limitations

- Target of 200 additional eligible files not met (`85` acquired; `.xml`, `.ndjson`, `.log`, and large binary remain underrepresented).
- Single-run timing (`warmup=0, measured=1`) and no `tracemalloc` peak memory pass on the 27-file sample.
- **`strategy.py` remains the default production strategy.**
