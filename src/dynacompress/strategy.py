"""Strategy selection mapping content profiles and modes to compression plans."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .detector import FileProfile, analyze_file

VALID_MODES = ("auto", "fast", "balanced", "max")
VALID_CODECS = ("zstd", "gzip", "bz2", "lzma", "brotli", "store")

MIB = 1024 * 1024


@dataclass(frozen=True)
class CompressionPlan:
    """Concrete execution plan selected for compressing an input file."""

    codec: str
    level: int
    chunk_size: int
    threads: int = 1
    store: bool = False
    dict_id: str | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize plan to a JSON-friendly dictionary."""
        return asdict(self)


def choose_strategy(
    path: str | Path,
    mode: str = "auto",
    *,
    codec_override: str | None = None,
    level_override: int | None = None,
    chunk_size: int | None = None,
    threads: int = 1,
    dict_id: str | None = None,
) -> tuple[CompressionPlan, FileProfile]:
    """Select an optimal CompressionPlan given a file path, mode, and optional overrides."""
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid mode '{mode}'. Choose from: {', '.join(VALID_MODES)}.")

    profile = analyze_file(path)
    threads = max(1, int(threads))

    if codec_override is not None:
        codec = codec_override.lower()
        if codec not in VALID_CODECS:
            raise ValueError(f"Invalid codec '{codec}'. Choose from: {', '.join(VALID_CODECS)}.")
        level = level_override if level_override is not None else _default_level(codec, mode)
        csize = chunk_size if chunk_size is not None else _default_chunk(codec, mode)
        plan = CompressionPlan(
            codec=codec,
            level=level,
            chunk_size=0 if codec == "store" else csize,
            threads=1 if codec == "store" else threads,
            store=(codec == "store"),
            dict_id=dict_id if codec == "zstd" else None,
            reason=f"Explicit codec override '{codec}' (mode={mode}).",
        )
        return plan, profile

    # Empty files: store avoids unnecessary framing overhead.
    if profile.size_bytes == 0:
        return (
            CompressionPlan(
                codec="store",
                level=0,
                chunk_size=0,
                threads=1,
                store=True,
                reason="Empty file stored without compression overhead.",
            ),
            profile,
        )

    # Already-compressed containers/media/high-entropy payloads in auto/balanced/fast modes.
    if profile.already_compressed and mode != "max":
        why = (
            f"Detected format '{profile.magic_type}'"
            if profile.magic_type
            else f"High entropy ({profile.entropy:.2f} bits/byte)"
        )
        return (
            CompressionPlan(
                codec="store",
                level=0,
                chunk_size=0,
                threads=1,
                store=True,
                reason=f"{why}; storing losslessly to avoid expansion/wasted CPU.",
            ),
            profile,
        )

    if mode == "fast":
        codec, level, csize = "zstd", 3, 1 * MIB
        reason = "Fast mode prioritizes throughput with zstd level 3."
    elif mode == "max":
        if profile.already_compressed:
            codec, level, csize = "store", 0, 0
            reason = "Already-compressed/incompressible input; stored even in max mode."
        elif profile.likely_text and profile.size_bytes <= 10 * MIB:
            codec, level, csize = "brotli", 9, 1 * MIB
            reason = "Max mode selects brotli quality 9 for compact text compression."
        else:
            codec, level, csize = "lzma", 6, 1 * MIB
            reason = "Max mode selects lzma preset 6 for highest archival ratio."
    elif mode == "balanced":
        codec, level, csize = "zstd", 6, 2 * MIB
        reason = "Balanced mode selects zstd level 6 for strong ratio and speed."
    else:
        # auto mode heuristics
        if profile.likely_structured:
            codec, level, csize = "zstd", 9, 4 * MIB
            reason = "Structured text (CSV/JSON/NDJSON/LOG) favors zstd level 9."
        elif profile.likely_text:
            codec, level, csize = "zstd", 8, 4 * MIB
            reason = "Text content (high ASCII ratio, low entropy) favors zstd level 8."
        elif profile.entropy < 6.5:
            codec, level, csize = "zstd", 7, 2 * MIB
            reason = f"Low-entropy binary ({profile.entropy:.2f} bits/byte) favors zstd level 7."
        else:
            codec, level, csize = "zstd", 5, 2 * MIB
            reason = (
                f"Moderate-entropy binary ({profile.entropy:.2f} bits/byte) favors zstd level 5."
            )

    if level_override is not None:
        level = level_override
    if chunk_size is not None and codec != "store":
        csize = chunk_size

    return (
        CompressionPlan(
            codec=codec,
            level=level,
            chunk_size=csize,
            threads=1 if codec == "store" else threads,
            store=(codec == "store"),
            dict_id=dict_id if codec == "zstd" else None,
            reason=reason,
        ),
        profile,
    )


def _default_level(codec: str, mode: str) -> int:
    table: dict[str, dict[str, int]] = {
        "zstd": {"fast": 3, "balanced": 6, "auto": 6, "max": 19},
        "gzip": {"fast": 3, "balanced": 6, "auto": 6, "max": 9},
        "bz2": {"fast": 3, "balanced": 6, "auto": 6, "max": 9},
        "lzma": {"fast": 1, "balanced": 5, "auto": 6, "max": 7},
        "brotli": {"fast": 4, "balanced": 6, "auto": 6, "max": 9},
        "store": {"fast": 0, "balanced": 0, "auto": 0, "max": 0},
    }
    return table[codec][mode]


def _default_chunk(codec: str, mode: str) -> int:
    if codec == "store":
        return 0
    if mode == "fast":
        return 1 * MIB
    if mode == "max":
        return 1 * MIB
    return 4 * MIB if codec == "zstd" else 2 * MIB
