# Phase 21.0 — Acquisition Pipeline Architecture

1. **Manifest-driven fetch:** Pin exact repo commit SHA or release tag per source in `datasets/metadata/phase21_registry.json`.
2. **SHA-256 verification & provenance:** Record source URL, license, commit SHA, file size, and SHA-256 in `datasets/metadata/downloads/<source>.json`.
3. **Global deduplication:** Reject exact SHA-256 duplicates against existing `phase18_canonical_index.json`.
4. **Classification:** Tag format, extension, MIME, size bucket (`tiny`/`small`/`medium`/`large`/`very_large`), and `is_synthetic=False`.
5. **Failure logging:** Record HTTP/extraction failures in `*_failures.jsonl`; never silently skip.
