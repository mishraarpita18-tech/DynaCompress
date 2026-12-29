# DynaCompress — Phase 21.12 Decompression Benchmark Report

**Date:** 2026-12-30  
**Environment:** Windows 11 (`10.0.26200-SP0`), Python `3.14.6`, `8` logical CPUs

---

## 1. Decompression on 512 KiB Varied JSON Text (`524,288 B`, 1 warmup + 5 repeats)

| Codec:Level | Baseline Med (ms) | Optimized Med (ms) | Opt p95 (ms) | Opt Throughput (MiB/s) | SHA-256 Verified |
|---|---:|---:|---:|---:|---|
| `store:0` | 19.390 | 20.782 | 21.947 | 24.06 | **PASS** |
| `zstd:3` | 15.630 | 19.427 | 19.653 | 25.74 | **PASS** |
| `zstd:6` | 18.791 | 18.879 | 27.181 | 26.48 | **PASS** |
| `zstd:9` | 17.604 | 19.900 | 23.842 | 25.13 | **PASS** |
| `gzip:1` | 18.857 | 18.137 | 19.192 | 27.57 | **PASS** |
| `gzip:6` | 18.377 | 19.478 | 21.810 | 25.67 | **PASS** |
| `brotli:4` | 19.288 | 20.476 | 21.920 | 24.42 | **PASS** |
| `bz2:6` | 32.814 | 30.860 | 40.331 | 16.20 | **PASS** |
| `lzma:3` | 23.676 | 24.179 | 30.644 | 20.68 | **PASS** |

---

## 2. Large-File Decompression & Manifest Verification (8 MiB)

| Operation | Baseline Med (ms) | Optimized Med (ms) | Opt Throughput (MiB/s) |
|---|---:|---:|---:|
| `store:0` decomp (text) | 40.634 | 53.788 | 148.73 |
| `zstd:6` decomp (text) | 101.274 | 111.321 | 71.86 |
| `gzip:6` decomp (text) | 53.154 | 54.321 | 147.27 |
| `store:0` decomp (binary) | 53.873 | 37.748 | 211.93 |
| `verify_manifest()` (`zstd:6`, 8 MiB) | *Not separately measured* | **116.472** | ~68.69 |

---

## 3. Observations

- `decompress_file()` preserves atomic temp-file writes (`atomic_write_bytes`) and `DecompressionGuard` without format changes.
- `verify_manifest()` now streams directly through `_HashingSink` in memory, eliminating temporary-file creation, `os.fsync()`, and the second disk read pass.
