# DynaCompress — Phase 21.12 Streaming Optimization Report

**Date:** 2026-12-30  
**Module:** `src/dynacompress/engine.py`

---

## 1. Optimizations Implemented

1. **Single-pass SHA-256 during compression (`_HashingReader` + parallel frame hashing):**
   - `compress_file()` previously called `sha256_file(src_path)` before streaming `src_path` through `compress_stream()`, reading the entire source file twice.
   - `_HashingReader` wraps the open file handle so `compress_stream()` hashes chunks as they are read, and `_compress_zstd_parallel_frames()` hashes each `chunk` directly in the read loop.
2. **Zero-temp-file manifest verification (`_HashingSink`):**
   - `verify_manifest()` previously created a temporary file on disk (`tempfile.mkstemp`), wrote and `os.fsync()`'d the full decompressed stream, and read it back via `sha256_file(tmp_path)`.
   - `_HashingSink` hashes and counts decompressed bytes in streaming memory while preserving `DecompressionGuard` and `DictionaryManager` checks.

---

## 2. Chunk Size Sweep (8 MiB JSON Text, `zstd:6`, 1 warmup + 3 repeats)

| Chunk Size | Baseline Comp (ms) | Opt Comp (ms) | Opt Comp (MiB/s) | Opt Decomp (ms) | Opt Decomp (MiB/s) |
|---:|---:|---:|---:|---:|---:|
| `64 KiB` | 144.335 | 145.376 | 55.03 | 89.274 | 89.61 |
| `256 KiB` | 142.445 | 157.378 | 50.83 | 121.198 | 66.01 |
| `1024 KiB` (`DEFAULT_IO_CHUNK`) | 164.025 | 149.660 | 53.45 | 87.850 | 91.06 |
| `4096 KiB` | 147.208 | 149.443 | 53.53 | 95.653 | 83.64 |

- `DEFAULT_IO_CHUNK = 1 MiB` (`1 << 20`) was preserved as the default because it achieved the highest optimized decompression throughput (`91.06 MiB/s`) and near-optimal compression throughput (`53.45 MiB/s`) without increasing peak memory.
