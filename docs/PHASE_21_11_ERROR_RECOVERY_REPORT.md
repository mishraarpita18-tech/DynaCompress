# Phase 21.11.6 — Corruption and Error Recovery Report

**Date:** 2026-12-29  
**Scope:** Malformed compressed streams across all 5 compression codecs (`zstd`, `gzip`, `bz2`, `lzma`, `brotli`), invalid metadata manifests, unsupported codec IDs, and invalid paths.  
**Result:** **23 / 26 checks PASS; 3 manifest-less stream-validation gaps identified**.

---

## 1. Stream Corruption Matrix (Manifest-less `decompress_file`)

| Codec | Truncated Stream | Empty (`0 B`) Stream | Invalid Header | Corrupted Middle Bytes | Leaked Output File on Error |
|---|---|---|---|---|---|
| `zstd` | **FAIL** (wrote `0 B` without raising) | **FAIL** (wrote `0 B` without raising) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | `0` on raised errors; `0 B` written on silent EOF |
| `gzip` | **PASS** (`CorruptedDataError`) | **FAIL** (wrote `0 B` without raising) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | `0` on raised errors; `0 B` written on silent EOF |
| `bz2` | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | `0` |
| `lzma` | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | `0` |
| `brotli` | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | **PASS** (`CorruptedDataError`) | `0` |

---

## 2. Metadata, Codec & Path Error Handling

| Test Case | Expected | Observed | Status |
|---|---|---|---|
| Unsupported codec identifier (`get_codec("nonexistent_codec")`) | `UnsupportedCodecError` | Raised `UnsupportedCodecError` | **PASS** |
| Manifest wrong `orig_bytes` (`verify_manifest`) | `IntegrityError` | Raised `IntegrityError` (`Decompressed size mismatch`) | **PASS** |
| Invalid JSON manifest (`verify_manifest`) | `ManifestError` | Raised `ManifestError` | **PASS** |
| Manifest missing required `sha256` field | `ManifestError` | Raised `ManifestError` | **PASS** |
| Missing manifest file (`verify_manifest`) | `ManifestError` | Raised `ManifestError` | **PASS** |
| Missing compressed input file (`decompress_file`) | `FileNotFoundError` | Raised `FileNotFoundError` | **PASS** |

---

## 3. Defects Identified

1. **Manifest-less `zstd` truncated stream (`codecs.py`):** `ZstdCodec.decompress_stream()` uses `dctx.stream_reader(src, read_across_frames=True)` which stops cleanly at EOF even if the frame is incomplete/truncated (returning `0` bytes for a single truncated frame).
2. **Manifest-less empty (`0 B`) `.zst` and `.gz` streams (`codecs.py`):** Neither `ZstdCodec.decompress_stream()` nor `GzipCodec.decompress_stream()` rejects an empty `0 B` compressed input stream (unlike `Bz2Codec`, `LzmaCodec`, and `BrotliCodec`, which all raise `CorruptedDataError`). Note: `verify_manifest()` catches this via `orig_bytes` and `sha256` checks when a `.dfc.json` manifest is used.
