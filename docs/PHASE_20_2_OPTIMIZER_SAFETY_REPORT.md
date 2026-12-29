# Phase 20.2 — Optimizer Safety & Hard Constraints Report

**Date:** 2026-12-29  
**Status:** **COMPLETED**

## Hard Constraints vs Soft Preferences (`optimizer.py`)

- **Hard constraints** (candidates violating any are strictly rejected before ranking):
  1. `allowed_codecs` (supported & permitted codec families)
  2. `allowed_levels` (per-codec `[lo, hi]` compression-level bounds)
  3. `max_ratio` (maximum acceptable predicted compression ratio)
  4. `min_comp_mbps` / `min_decomp_mbps` (minimum throughput bounds)
  5. `max_memory_mb` (maximum predicted memory bound)
  6. `max_uncertainty` (ensemble disagreement cutoff)
  7. Physical bounds & finiteness (`NaN`/`Inf` rejection)
  8. Operating-domain size guard (`file_size_bytes >= 10_000`)
- **Soft preferences** (normalized weighted utility over surviving candidates):
  - `FAST`: `0.10*r + 0.70*c + 0.20*d`
  - `BALANCED`: `0.50*r + 0.35*c + 0.15*d`
  - `MAX`: `0.85*r + 0.10*c + 0.05*d`
- **Deterministic tie-breaking:** Candidates are sorted by `(codec, level)` before selection, ensuring order-independent determinism.
- **Empty / all-rejected handling:** Returns `GuardedOptimizerResult(selected=None, used_fallback=True, reason=...)` to trigger `strategy.py`.
