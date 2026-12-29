# Phase 20.6 — Reliability Report

- Latest test suite: **`52 passed`** (0 failed, 0 skipped), `ruff check src tests` exit `0`.
- Covers default CLI compatibility, `--strategy ml-experimental` + `--ml-diagnostics`, tiny-file fallback, missing model fallback, invalid/NaN/Inf/negative rejection, hard constraints (`max_memory_mb`, `allowed_codecs`, `allowed_levels`), deterministic tie-breaking, and SHA-256 verification.
