"""Content detection via magic bytes, MIME type, and streaming byte statistics."""

from __future__ import annotations

import math
import mimetypes
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

# Ordered longest-prefix-first where prefixes could overlap.
MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\xfd7zXZ\x00", "xz"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\x28\xb5\x2f\xfd", "zstd"),
    (b"\x1f\x8b", "gzip"),
    (b"BZh", "bz2"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"PK\x03\x04", "zip"),
    (b"PK\x05\x06", "zip"),
    (b"fLaC", "flac"),
    (b"OggS", "ogg"),
    (b"%PDF-", "pdf"),
    (b"7z\xbc\xaf\x27\x1c", "7z"),
)

COMPRESSED_MAGIC_TYPES = frozenset({"gzip", "bz2", "xz", "zstd", "zip", "7z"})
COMPRESSED_MEDIA_TYPES = frozenset({"jpeg", "png", "gif", "flac", "ogg", "webp", "mp4"})
TEXT_EXTENSIONS = frozenset(
    {
        ".txt",
        ".log",
        ".md",
        ".csv",
        ".tsv",
        ".json",
        ".ndjson",
        ".jsonl",
        ".xml",
        ".yaml",
        ".yml",
        ".html",
        ".htm",
        ".css",
        ".js",
        ".ts",
        ".py",
        ".sql",
        ".ini",
        ".cfg",
        ".toml",
    }
)
STRUCTURED_TEXT_EXTENSIONS = frozenset({".csv", ".tsv", ".json", ".ndjson", ".jsonl", ".log"})
DEFAULT_SAMPLE_BYTES = 256 * 1024


@dataclass(frozen=True)
class FileProfile:
    """Measured content characteristics used by the strategy selector."""

    path: str
    size_bytes: int
    magic_type: str | None
    mime_type: str
    extension: str
    entropy: float
    text_ratio: float
    newline_count: int
    sample_bytes: int
    likely_text: bool
    likely_structured: bool
    already_compressed: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize profile to a JSON-friendly dictionary."""
        return asdict(self)


def detect_magic_bytes(head: bytes) -> str | None:
    """Identify known file formats from leading magic bytes."""
    for signature, fmt in MAGIC_SIGNATURES:
        if head.startswith(signature):
            return fmt
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return "mp4"
    return None


def magic_type(path: str | Path) -> str | None:
    """Read leading bytes from path and identify magic format if known."""
    with Path(path).open("rb") as fp:
        head = fp.read(32)
    return detect_magic_bytes(head)


def guess_mime(path: str | Path) -> str:
    """Guess MIME type from filename extension, defaulting to application/octet-stream."""
    p = Path(path)
    ext = p.suffix.lower()
    if ext in {".ndjson", ".jsonl"}:
        return "application/x-ndjson"
    if ext == ".log":
        return "text/plain"
    if ext == ".toml":
        return "application/toml"
    mt, _ = mimetypes.guess_type(str(p))
    return mt or "application/octet-stream"


def compute_entropy(data: bytes) -> float:
    """Compute Shannon entropy (bits/byte, range 0.0–8.0) of a byte buffer."""
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def sample_stats(path: str | Path, sample_size: int = DEFAULT_SAMPLE_BYTES) -> dict[str, Any]:
    """Compute entropy, printable ASCII ratio, newline count, and null-byte presence on a sample."""
    with Path(path).open("rb") as fp:
        buf = fp.read(sample_size)
    if not buf:
        return {"entropy": 0.0, "text_ratio": 0.0, "newline_count": 0, "sample_bytes": 0}
    total = len(buf)
    printable = sum(1 for b in buf if 32 <= b <= 126 or b in (9, 10, 13))
    has_null = b"\x00" in buf
    return {
        "entropy": round(compute_entropy(buf), 4),
        "text_ratio": round(printable / total, 4),
        "newline_count": buf.count(b"\n"),
        "sample_bytes": total,
        "has_null": has_null,
    }


def analyze_file(path: str | Path, sample_size: int = DEFAULT_SAMPLE_BYTES) -> FileProfile:
    """Build a complete FileProfile for strategy selection and CLI inspection."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Input file not found: '{p}'")

    size_bytes = p.stat().st_size
    ext = p.suffix.lower()
    mt = magic_type(p)
    mime = guess_mime(p)
    stats = sample_stats(p, sample_size=sample_size)

    already_compressed = (
        mt in COMPRESSED_MAGIC_TYPES
        or mt in COMPRESSED_MEDIA_TYPES
        or mime.startswith(("image/", "video/", "audio/"))
    )
    # High entropy (> 7.85 bits/byte) on non-text samples signals random or packed data.
    high_entropy_binary = (
        stats["sample_bytes"] >= 4096
        and stats["entropy"] >= 7.85
        and stats["text_ratio"] < 0.6
    )
    if high_entropy_binary and mt is None:
        already_compressed = True

    likely_text = (
        not stats.get("has_null", False)
        and (
            ext in TEXT_EXTENSIONS
            or mime.startswith("text/")
            or mime in {"application/json", "application/xml", "application/x-ndjson"}
            or (stats["text_ratio"] >= 0.75 and stats["entropy"] < 7.5)
        )
    )
    likely_structured = (
        ext in STRUCTURED_TEXT_EXTENSIONS
        or mime in {"text/csv", "application/json", "application/x-ndjson"}
    )

    return FileProfile(
        path=str(p),
        size_bytes=size_bytes,
        magic_type=mt,
        mime_type=mime,
        extension=ext,
        entropy=stats["entropy"],
        text_ratio=stats["text_ratio"],
        newline_count=stats["newline_count"],
        sample_bytes=stats["sample_bytes"],
        likely_text=likely_text,
        likely_structured=likely_structured,
        already_compressed=already_compressed,
    )
