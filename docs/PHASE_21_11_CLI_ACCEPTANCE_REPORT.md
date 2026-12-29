# Phase 21.11.2 — CLI Acceptance Testing Report

**Date:** 2026-12-29  
**Executable Tested:** `DynaCompress\.venv\Scripts\dfc.exe` (`dynacompress 0.1.0`)

---

## 1. Core CLI Acceptance Matrix

| # | Test Case | Command | Exit Code | Result | Observed Evidence |
|---|---|---|---|---|---|
| 1 | Application help | `dfc --help` | `0` | **PASS** | Prints `usage: dfc [-h] [--version]` and all 12 subcommands. |
| 2 | Version information | `dfc --version` | `0` | **PASS** | Prints `dynacompress 0.1.0`. |
| 3 | Codec availability | `dfc codecs` | `0` | **PASS** | JSON shows `zstd`, `gzip`, `bz2`, `lzma`, `brotli`, `store` all `true`. |
| 4 | Compress + output dir | `dfc compress above.md -o out/above.md.zst` | `0` | **PASS** | `codec=zstd level=8 ratio=0.0047 orig=17100 out=80`. |
| 5 | Existing output (no overwrite) | `dfc compress above.md -o out/above.md.zst` | `1` | **PASS** | `ERROR: Refusing to overwrite existing file ... Pass overwrite=True / --overwrite.` |
| 6 | Existing output (`--overwrite`) | `dfc compress above.md -o out/above.md.zst --overwrite` | `0` | **PASS** | Overwrites cleanly and updates output. |
| 7 | Decompress + output dir | `dfc decompress out/above.md.zst -o out/above.restored.md` | `0` | **PASS** | Restored 17,100 bytes; SHA-256 matches original. |
| 8 | Strategy `ml-experimental` | `dfc compress above.md -o out/above_ml.md.zst --strategy ml-experimental --mode balanced --ml-diagnostics` | `0` | **PASS** | Selected `ml-gbdt-p21_4:BALANCED`, printed JSON diagnostics. |
| 9 | Mode `auto` | `dfc compress above.md -o out/mode_auto.zst --mode auto` | `0` | **PASS** | `codec=zstd level=8`. |
| 10 | Mode `fast` | `dfc compress above.md -o out/mode_fast.zst --mode fast` | `0` | **PASS** | `codec=zstd level=3`. |
| 11 | Mode `balanced` | `dfc compress above.md -o out/mode_balanced.zst --mode balanced` | `0` | **PASS** | `codec=zstd level=6`. |
| 12 | Mode `max` | `dfc compress above.md -o out/mode_max.zst --mode max` | `0` | **PASS** | `codec=brotli level=9`. |
| 13 | Invalid `--mode` | `dfc compress above.md --mode invalid_mode` | `2` | **PASS** | Argparse rejects invalid choice. |
| 14 | Invalid `--strategy` | `dfc compress above.md --strategy invalid_strat` | `2` | **PASS** | Argparse rejects invalid choice. |
| 15 | Missing input file | `dfc compress missing.txt` | `1` | **PASS** | `ERROR: Source file not found: ...` |
| 16 | Permission-denied overwrite | `dfc compress above.md -o out/readonly.zst --overwrite` (`0444`) | `1` | **PARTIAL (DEFECT)** | Exited non-zero (`1`), but printed an unhandled Python `Traceback` (`PermissionError`) instead of a clean `ERROR:` message. |

---

## 2. `inspect-strategy` Acceptance Matrix (Read-Only Verified)

All existing input files had identical SHA-256 hashes and `mtime_ns` timestamps before and after `dfc inspect-strategy`.

| # | Scenario | Exit Code | `ml_eligible` | `used_fallback` | `selected_strategy` | Result |
|---|---|---|---|---|---|---|
| 1 | Eligible `.md` > 10,240 B (`17,100 B`) | `0` | `true` | `false` | `ml-gbdt-p21_4:BALANCED` | **PASS** |
| 2 | Eligible `.txt` < 10,240 B (`10,239 B`) | `0` | `false` | `true` | `rule-based` | **PASS** |
| 3 | Eligible `.txt` == `10,240 B` | `0` | `true` | `false` | `ml-gbdt-p21_4:BALANCED` | **PASS** |
| 4 | Binary `.png` > 10,240 B (`12,008 B`) | `0` | `false` | `true` | `rule-based` | **PASS** |
| 5 | Unsupported `.custom` (`14,000 B`) | `0` | `false` | `true` | `rule-based` | **PASS** |
| 6 | Empty `.txt` (`0 B`) | `0` | `false` | `true` | `rule-based` | **PASS** |
| 7 | Missing file | `1` | N/A | N/A | N/A | **PASS** (`ERROR:` on missing input) |
| 8 | Invalid `--strategy` | `2` | N/A | N/A | N/A | **PASS** (argparse exit 2) |
| 9 | Invalid `--mode` | `2` | N/A | N/A | N/A | **PASS** (argparse exit 2) |

---

## 3. Defects Found

- **Minor Defect (`cli.py`):** `PermissionError` (and general `OSError` during file I/O) is not caught in `cli.main()`, causing an unhandled traceback on permission-denied writes. Recommended minimal fix: catch `PermissionError` / `OSError` in `cli.main()` and emit `ERROR: ...` with exit code `1`.
