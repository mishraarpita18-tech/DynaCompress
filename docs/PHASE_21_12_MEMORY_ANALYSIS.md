# DynaCompress — Phase 21.12 Memory Analysis Report

**Date:** 2026-12-30  
**Measurement Method:** `tracemalloc.get_traced_memory()` in dedicated runs separate from timing.

---

## 1. Peak Traced Memory Comparison

| File | Size (B) | Codec | Baseline Comp Peak (KiB) | Optimized Comp Peak (KiB) | Baseline Decomp Peak (KiB) | Optimized Decomp Peak (KiB) |
|---|---:|---|---:|---:|---:|---:|
| `small_16k.json` | 16,384 | `zstd:6` | 4,500.81 | 4,500.82 | 1,302.37 | 1,302.37 |
| `med_512k.json` | 524,288 | `zstd:6` | 4,996.85 | 4,996.86 | 1,885.89 | 1,885.89 |
| `large_8m.json` | 8,388,608 | `zstd:6` | 8,581.34 | 8,580.95 | 9,082.63 | 9,082.63 |
| `small_16k.bin` | 16,384 | `store:0` | 1,300.00 | 1,300.01 | 1,299.45 | 1,299.45 |
| `large_8m.bin` | 8,388,608 | `store:0` | 2,310.02 | 2,310.04 | 2,307.44 | 2,307.44 |

---

## 2. Streaming Verification Memory (`verify_manifest`)

- `verify_manifest()` on 8 MiB `zstd:6` (`66,325 B` compressed): **9,411.75 KiB** (`~9.19 MiB`) peak traced memory (`_HashingSink` + `zstd` window + `1 MiB` I/O chunk) with **0 bytes** written to temporary disk files.

---

## 3. Observations

- Streaming memory stays bounded (`~2.25 MiB` for 8 MiB `store:0`; `~8.4–8.9 MiB` for 8 MiB `zstd:6` due to zstd's internal compression/decompression window buffers).
- Single-pass `_HashingReader` adds negligible Python memory (`+0.01–0.02 KiB`) while removing an entire disk-read pass.
