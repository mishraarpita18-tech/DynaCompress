"""Zstandard dictionary training, metadata management, and integrity validation."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from .codecs import HAS_ZSTANDARD, _zstd
from .exceptions import CodecUnavailableError, DictionaryError
from .security import sha256_bytes, sha256_file, write_bytes_atomic

DEFAULT_DICT_SIZE = 112 * 1024
DEFAULT_SAMPLE_CHUNK = 4096
DEFAULT_SAMPLES_PER_FILE = 50


@dataclass(frozen=True)
class DictionaryInfo:
    """Metadata describing a trained Zstandard dictionary."""

    dict_id: str
    path: str
    size_bytes: int
    sha256: str
    source_files: int
    sample_count: int


def _require_zstd() -> None:
    if not HAS_ZSTANDARD:
        raise CodecUnavailableError(
            "Dictionary training requires 'zstandard'. Install with: pip install zstandard"
        )


def train_dictionary(
    glob_pattern: str = "samples/*.log",
    *,
    root_dir: str | Path = ".",
    dict_size: int = DEFAULT_DICT_SIZE,
    output_path: str | Path | None = None,
    sample_chunk: int = DEFAULT_SAMPLE_CHUNK,
    samples_per_file: int = DEFAULT_SAMPLES_PER_FILE,
    seed: int = 42,
    overwrite: bool = False,
) -> DictionaryInfo:
    """Train a Zstandard compression dictionary from files matching glob_pattern."""
    _require_zstd()
    if dict_size < 1024:
        raise DictionaryError("dict_size must be at least 1024 bytes.")

    paths = sorted(p for p in Path(root_dir).glob(glob_pattern) if p.is_file())
    if not paths:
        raise DictionaryError(f"No sample files matched pattern '{glob_pattern}' in '{root_dir}'.")

    rng = random.Random(seed)  # noqa: S311 - deterministic corpus sampling, not crypto
    samples: list[bytes] = []
    for p in paths:
        data = p.read_bytes()
        if not data:
            continue
        if len(data) <= sample_chunk:
            samples.append(data)
            continue
        n_draws = min(samples_per_file, max(1, len(data) // sample_chunk))
        max_start = len(data) - sample_chunk
        for _ in range(n_draws):
            start = rng.randint(0, max_start)
            samples.append(data[start : start + sample_chunk])

    if len(samples) < 5:
        raise DictionaryError(
            f"Insufficient samples ({len(samples)}) to train a dictionary; "
            "provide more/larger files."
        )

    try:
        trained = _zstd.train_dictionary(dict_size, samples)
    except Exception as exc:
        raise DictionaryError(f"Zstandard dictionary training failed: {exc}") from exc

    raw_bytes = trained.as_bytes()
    digest = sha256_bytes(raw_bytes)
    dict_id = f"zstd_{digest[:12]}"
    dst = Path(output_path) if output_path is not None else Path(f"{dict_id}.dict")
    write_bytes_atomic(dst, raw_bytes, overwrite=overwrite)

    meta = DictionaryInfo(
        dict_id=dict_id,
        path=str(dst),
        size_bytes=len(raw_bytes),
        sha256=digest,
        source_files=len(paths),
        sample_count=len(samples),
    )
    meta_path = Path(f"{dst}.meta.json")
    write_bytes_atomic(
        meta_path,
        (json.dumps(asdict(meta), indent=2) + "\n").encode("utf-8"),
        overwrite=overwrite,
    )
    return meta


class DictionaryManager:
    """Loads and validates Zstandard dictionary files with optional SHA-256 checks."""

    def __init__(self, store_dir: str | Path = ".") -> None:
        self.store_dir = Path(store_dir)

    def load(
        self,
        dict_path: str | Path,
        *,
        expected_sha256: str | None = None,
    ) -> tuple[bytes, str, str]:
        """Load dictionary bytes and return (bytes, dict_id, sha256)."""
        p = Path(dict_path)
        if not p.is_file():
            candidate = self.store_dir / p
            if candidate.is_file():
                p = candidate
            else:
                raise DictionaryError(f"Dictionary file not found: '{dict_path}'.")

        actual_sha = sha256_file(p)
        if expected_sha256 is not None and actual_sha.lower() != expected_sha256.lower():
            raise DictionaryError(
                f"Dictionary SHA-256 mismatch for '{p}': "
                f"expected {expected_sha256[:12]}..., got {actual_sha[:12]}..."
            )
        raw = p.read_bytes()
        if not raw:
            raise DictionaryError(f"Dictionary file '{p}' is empty.")
        return raw, f"zstd_{actual_sha[:12]}", actual_sha
