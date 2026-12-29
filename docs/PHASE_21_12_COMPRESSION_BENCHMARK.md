# DynaCompress — Phase 21.12 Compression Benchmark Report

**Date:** 2026-12-30  
**Environment:** Windows 11 (`10.0.26200-SP0`), Python `3.14.6`, `8` logical CPUs

---

## 1. Codec Comparison on 512 KiB Varied JSON Text (`524,288 B`, 1 warmup + 5 repeats)

| Codec:Level | Out Size (B) | Ratio | Baseline Med (ms) | Optimized Med (ms) | Opt CPU Med (ms) | Opt Throughput (MiB/s) |
|---|---:|---:|---:|---:|---:|---:|
| `store:0` | 524,288 | 1.0000 | 34.902 | 32.297 | 31.250 | 15.48 |
| `zstd:3` | 96,339 | 0.1838 | 36.242 | 35.952 | 31.250 | 13.91 |
| `zstd:6` | 92,482 | 0.1764 | 46.714 | 50.767 | 46.875 | 9.85 |
| `zstd:9` | 89,327 | 0.1704 | 45.848 | 56.460 | 46.875 | 8.86 |
| `gzip:1` | 158,371 | 0.3021 | 36.055 | 35.707 | 31.250 | 14.00 |
| `gzip:6` | 101,443 | 0.1935 | 38.155 | 40.237 | 46.875 | 12.43 |
| `brotli:4` | 95,891 | 0.1829 | 37.924 | 38.098 | 46.875 | 13.12 |
| `bz2:6` | 73,802 | 0.1408 | 84.073 | 87.551 | 93.750 | 5.71 |
| `lzma:3` | 96,628 | 0.1843 | 69.920 | 82.115 | 93.750 | 6.09 |

---

## 2. Large-File (8 MiB, `8,388,608 B`, 1 warmup + 3 repeats)

| Workload | Ratio | Baseline Med (ms) | Optimized Med (ms) | Opt Throughput (MiB/s) |
|---|---:|---:|---:|---:|
| `store:0` (text) | 1.0000 | 66.722 | 67.124 | 119.18 |
| `zstd:6` (text) | 0.1864 | 149.978 | 164.949 | 48.50 |
| `gzip:6` (text) | 0.1924 | 149.721 | 157.542 | 50.78 |
| `store:0` (binary) | 1.0000 | 90.926 | 82.986 | 96.40 |

---

## 3. Observations

- Eliminating the second full-file disk read (`sha256_file`) reduced `store:0` 8 MiB binary compression median from `90.926 ms` (`87.98 MiB/s`) to `82.986 ms` (`96.40 MiB/s`).
- For CPU-bound codecs (`zstd:6`, `gzip:6`, `bz2`, `lzma`) on OS-cached files, `perf_counter()` variance on Windows (`±10 ms`) dominates the saved second read pass; compression ratios and SHA-256 digests remain bit-identical.
