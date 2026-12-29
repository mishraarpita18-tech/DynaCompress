"""Manifest (.dfc.json) schema, atomic serialization, and validation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .exceptions import ManifestError
from .security import write_bytes_atomic

MANIFEST_VERSION = "1.0"
REQUIRED_FIELDS = (
    "source",
    "output",
    "codec",
    "level",
    "chunk",
    "sha256",
    "orig_bytes",
    "out_bytes",
)


@dataclass(frozen=True)
class Manifest:
    """Integrity and metadata manifest accompanying each compressed artifact."""

    source: str
    output: str
    codec: str
    level: int
    chunk: int
    sha256: str
    orig_bytes: int
    out_bytes: int
    dict_id: str | None = None
    dict_sha256: str | None = None
    mode: str = "auto"
    parallel: bool = False
    frame_count: int = 1
    reason: str = ""
    timestamp_utc: str = ""
    version: str = MANIFEST_VERSION

    @property
    def compression_ratio(self) -> float:
        """Return output/original byte ratio (smaller is better); 0.0 for empty files."""
        if self.orig_bytes <= 0:
            return 0.0
        return self.out_bytes / self.orig_bytes

    def to_dict(self) -> dict[str, Any]:
        """Serialize manifest to a JSON-compatible dictionary."""
        data = asdict(self)
        if not data["timestamp_utc"]:
            data["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        return data


def manifest_path_for(output_path: str | Path) -> Path:
    """Return canonical manifest path `<output>.dfc.json`."""
    return Path(f"{output_path}.dfc.json")


def save_manifest(
    manifest: Manifest,
    path: str | Path | None = None,
    *,
    overwrite: bool = True,
) -> Path:
    """Atomically write a Manifest as formatted JSON."""
    target = Path(path) if path is not None else manifest_path_for(manifest.output)
    payload = (json.dumps(manifest.to_dict(), indent=2, sort_keys=True) + "\n").encode("utf-8")
    return write_bytes_atomic(target, payload, overwrite=overwrite)


def load_manifest(path: str | Path) -> Manifest:
    """Load and validate a `.dfc.json` manifest file."""
    p = Path(path)
    if not p.is_file():
        raise ManifestError(f"Manifest file not found: '{p}'")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"Invalid manifest JSON in '{p}': {exc}") from exc

    if not isinstance(raw, dict):
        raise ManifestError(f"Manifest root must be a JSON object in '{p}'.")

    missing = [field for field in REQUIRED_FIELDS if field not in raw]
    if missing:
        raise ManifestError(f"Manifest '{p}' missing required fields: {', '.join(missing)}.")

    sha = raw["sha256"]
    if not isinstance(sha, str) or len(sha) != 64:
        raise ManifestError(f"Manifest '{p}' contains an invalid SHA-256 digest.")

    if not isinstance(raw["orig_bytes"], int) or raw["orig_bytes"] < 0:
        raise ManifestError(f"Manifest '{p}' has invalid orig_bytes.")
    if not isinstance(raw["out_bytes"], int) or raw["out_bytes"] < 0:
        raise ManifestError(f"Manifest '{p}' has invalid out_bytes.")

    return Manifest(
        source=str(raw["source"]),
        output=str(raw["output"]),
        codec=str(raw["codec"]),
        level=int(raw["level"]),
        chunk=int(raw["chunk"]),
        sha256=sha.lower(),
        orig_bytes=raw["orig_bytes"],
        out_bytes=raw["out_bytes"],
        dict_id=raw.get("dict_id"),
        dict_sha256=raw.get("dict_sha256"),
        mode=str(raw.get("mode", "auto")),
        parallel=bool(raw.get("parallel", False)),
        frame_count=int(raw.get("frame_count", 1)),
        reason=str(raw.get("reason", "")),
        timestamp_utc=str(raw.get("timestamp_utc", "")),
        version=str(raw.get("version", MANIFEST_VERSION)),
    )
