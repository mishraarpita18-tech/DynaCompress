# Phase 20.3 — Opt-In ML CLI Integration

- **Default behavior unchanged:** `dfc compress <file>` uses rule-based `strategy.py`.
- **Opt-in flag:** `dfc compress <file> --strategy ml-experimental [--ml-diagnostics]`
- **Safe fallback:** Automatically falls back to `strategy.py` on:
  - Missing model artifact
  - File size `< 10,000` B (tiny/empty files)
  - Low confidence or invalid/out-of-bounds prediction
  - Any runtime/schema exception
- **No duplicate compression pipeline:** Reuses the existing `compress_file()` execution path verbatim.
