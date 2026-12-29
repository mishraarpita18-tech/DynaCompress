# Phase 21.11.3 — Compression and Decompression Integrity Report

**Date:** 2026-12-29  
**Primary Requirement:** `SHA256(original) == SHA256(decompressed)` and exact byte-for-byte equality across all tested formats and edge cases.  
**Result:** **39 / 39 (100%) PASS**

---

## 1. Real-World Dataset Round-Trip Results

Representative files (`>= 10,240 bytes`, plus `twbs_bootstrap.zip` at `15,619,107 bytes`) from `datasets/raw/` were compressed, verified on disk, decompressed, and compared by SHA-256 and raw byte equality.

| Format | Sample File | Orig Size (B) | Strategy | Codec:Level | Out Size (B) | Ratio | Comp (ms) | Decomp (ms) | SHA-256 & Bytes Match |
|---|---|---|---|---|---|---|---|---|---|
| `.bmp` | `014_reallybig.bmp` | 24,630 | `rule-based` | `store:0` | 24,630 | 1.0000 | 29.82 | 16.12 | **PASS** |
| `.css` | `4df5807d5807_bootstrap.css` | 544,558 | `rule-based` | `zstd:6` | 54,119 | 0.0994 | 27.33 | 16.95 | **PASS** |
| `.csv` | `2c53dd42a37d_delta_byte_array_expect.csv` | 98,369 | `rule-based` | `zstd:6` | 32,236 | 0.3277 | 15.41 | 12.08 | **PASS** |
| `.html` | `cp.html` | 24,603 | `rule-based` | `zstd:6` | 8,097 | 0.3291 | 8.75 | 8.66 | **PASS** |
| `.jpg` | `004_app13-multiple.jpg` | 80,337 | `rule-based` | `store:0` | 80,337 | 1.0000 | 19.30 | 19.91 | **PASS** |
| `.js` | `00624f623e85_ajax.js` | 23,698 | `rule-based` | `zstd:6` | 7,899 | 0.3333 | 9.85 | 3.26 | **PASS** |
| `.json` | `200e7f7f7226_cases.json` | 41,159 | `rule-based` | `zstd:6` | 2,806 | 0.0682 | 9.20 | 19.42 | **PASS** |
| `.log` | `001_kafkaServer-gc.log` | 772,173 | `rule-based` | `zstd:6` | 51,739 | 0.0670 | 30.77 | 16.54 | **PASS** |
| `.md` | `2048cf76526e_README.md` | 47,567 | `rule-based` | `zstd:6` | 12,771 | 0.2685 | 11.46 | 15.41 | **PASS** |
| `.ndjson` | `051_acsc-2020-008-IOCs.ndjson` | 16,965 | `rule-based` | `zstd:6` | 4,156 | 0.2450 | 21.27 | 9.43 | **PASS** |
| `.parquet` | `1dd1eee6a85f_crs-geography.parquet` | 15,903 | `rule-based` | `zstd:6` | 1,066 | 0.0670 | 8.08 | 5.44 | **PASS** |
| `.png` | `003_blend_op_over_near_transparent.png` | 28,791 | `rule-based` | `store:0` | 28,791 | 1.0000 | 6.72 | 13.24 | **PASS** |
| `.py` | `benchmarker.py` | 14,639 | `rule-based` | `zstd:6` | 3,917 | 0.2676 | 8.31 | 11.32 | **PASS** |
| `.tif` | `000_12bit.cropped.tif` | 15,268 | `rule-based` | `store:0` | 15,268 | 1.0000 | 8.70 | 18.19 | **PASS** |
| `.txt` | `alice29.txt` | 148,481 | `rule-based` | `zstd:6` | 52,323 | 0.3524 | 21.50 | 12.42 | **PASS** |
| `.xml` | `000_pom.xml` | 20,404 | `rule-based` | `zstd:6` | 3,420 | 0.1676 | 8.39 | 4.94 | **PASS** |
| `.yml` | `8c33f6c21ad2_release-branch.yml` | 11,396 | `rule-based` | `zstd:6` | 2,170 | 0.1904 | 6.99 | 12.73 | **PASS** |
| `.zip` (large) | `twbs_bootstrap.zip` | 15,619,107 | `rule-based` | `store:0` | 15,619,107 | 1.0000 | 84.76 | 46.03 | **PASS** |

*Note:* When `_resolve_ml_experimental()` was invoked from a non-repo working directory, it safely fell back to `rule-based` (`zstd:6`) across all 11 allowlisted text formats and passed 11/11 round trips. Live `ml-experimental` codec selection from `DynaCompress/` is also verified in Phase 21.11.2 (`gzip:6` on `above.md`) and Phase 21.11.7.

---

## 2. Edge-Case Integrity Results

| Edge Case | File | Size (B) | Codec:Level | Out Size (B) | Ratio | SHA-256 & Bytes Match |
|---|---|---|---|---|---|---|
| Empty file | `empty.txt` | 0 | `store:0` | 0 | 0.0000 | **PASS** |
| Very small (1 B) | `one.txt` | 1 | `zstd:6` | 14 | 14.0000 | **PASS** |
| Unusual filename | `weird name (1) [test] & #2.txt` | 1,250 | `zstd:6` | 46 | 0.0368 | **PASS** |
| Unicode filename | `tést_файл_α_压缩.txt` | 1,250 | `zstd:6` | 46 | 0.0368 | **PASS** |
| Random binary | `random.bin` | 32,768 | `store:0` | 32,768 | 1.0000 | **PASS** |
| Zero bytes | `zeros.bin` | 32,768 | `zstd:6` | 22 | 0.0007 | **PASS** |
| Misleading ext (PNG bytes as `.txt`) | `fake_png.txt` | 16,008 | `store:0` | 16,008 | 1.0000 | **PASS** |
| Misleading ext (ASCII text as `.png`) | `fake_txt.png` | 17,400 | `store:0` | 17,400 | 1.0000 | **PASS** |

*Observation on `fake_png.txt`:* Even though the extension is `.txt`, `detector.py` inspected magic bytes (`\x89PNG`) and high entropy, safely selecting `store:0` instead of wasting CPU or entering ML.
