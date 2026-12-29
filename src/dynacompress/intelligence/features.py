"""Bounded-memory streaming content feature extraction for dataset intelligence."""

from __future__ import annotations

import csv
import json
import math
import statistics
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from ..detector import detect_magic_bytes, guess_mime
from ..security import sha256_file, write_bytes_atomic

DEFAULT_STREAM_CHUNK = 64 * 1024  # 64 KiB chunks for chunk-level entropy variation
DEFAULT_SAMPLE_BYTES = 256 * 1024  # 256 KiB prefix sample entropy
DEFAULT_REPETITION_WINDOW = 8
MAX_SAMPLE_WINDOWS = 16_384


@dataclass(frozen=True)
class ContentFeatures:
    """Extracted statistical & format features for a single file (safe for CSV/JSONL)."""

    dataset_id: str
    file_path: str
    file_name: str
    file_sha256: str
    file_size: int
    extension: str
    mime_type: str
    magic_type: str
    shannon_entropy: float
    sample_entropy: float
    text_ratio: float
    printable_ratio: float
    newline_frequency: float
    unique_byte_count: int
    byte_dist_max_freq: float
    byte_dist_std: float
    byte_distribution_top16: str
    repetition_score: float
    chunk_count: int
    chunk_entropy_mean: float
    chunk_entropy_std: float
    chunk_entropy_min: float
    chunk_entropy_max: float
    # Phase 18 expanded content & structural features (zero benchmark leakage)
    alpha_ratio: float = 0.0
    digit_ratio: float = 0.0
    whitespace_ratio: float = 0.0
    punctuation_ratio: float = 0.0
    null_byte_ratio: float = 0.0
    is_likely_text: bool = False
    avg_line_length: float = 0.0
    bigram_unique_ratio: float = 0.0
    byte_entropy_ratio_to_max: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize features as a flat dictionary."""
        return asdict(self)


def _entropy_from_counts(counts: list[int] | Counter[int], total: int) -> float:
    if total <= 0:
        return 0.0
    items = counts.values() if isinstance(counts, Counter) else counts
    ent = 0.0
    for c in items:
        if c > 0:
            p = c / total
            ent -= p * math.log2(p)
    return ent


def _byte_repetition_score(sample: bytes, window: int = DEFAULT_REPETITION_WINDOW) -> float:
    """Estimate fraction of repeated k-byte windows inside a bounded sample (0.0–1.0)."""
    if len(sample) < window * 2:
        return 0.0
    step = max(1, (len(sample) - window) // MAX_SAMPLE_WINDOWS)
    seen: set[bytes] = set()
    total = 0
    repeats = 0
    for i in range(0, len(sample) - window + 1, step):
        gram = sample[i : i + window]
        total += 1
        if gram in seen:
            repeats += 1
        else:
            seen.add(gram)
    return round(repeats / max(1, total), 6)


def extract_file_features(
    path: str | Path,
    *,
    dataset_id: str = "unknown",
    chunk_size: int = DEFAULT_STREAM_CHUNK,
    sample_size: int = DEFAULT_SAMPLE_BYTES,
) -> ContentFeatures:
    """Extract content features via bounded-memory streaming over the entire file."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Feature extraction target not found: '{p}'.")

    file_size = p.stat().st_size
    ext = p.suffix.lower() or ""
    mime = guess_mime(p)
    file_sha = sha256_file(p)

    byte_counts = [0] * 256
    printable_count = 0
    text_char_count = 0
    newline_count = 0
    total_read = 0
    head_buf = bytearray()
    sample_buf = bytearray()
    chunk_entropies: list[float] = []

    with p.open("rb") as fp:
        while chunk := fp.read(chunk_size):
            n = len(chunk)
            total_read += n
            if len(head_buf) < 32:
                head_buf.extend(chunk[: 32 - len(head_buf)])
            if len(sample_buf) < sample_size:
                sample_buf.extend(chunk[: sample_size - len(sample_buf)])

            local_counts = Counter(chunk)
            for b_val, cnt in local_counts.items():
                byte_counts[b_val] += cnt
                if 32 <= b_val <= 126:
                    printable_count += cnt
                    text_char_count += cnt
                elif b_val in (9, 10, 13):
                    text_char_count += cnt
            newline_count += local_counts.get(10, 0)
            chunk_entropies.append(_entropy_from_counts(local_counts, n))

    mt = detect_magic_bytes(bytes(head_buf)) or "none"

    if total_read == 0:
        return ContentFeatures(
            dataset_id=dataset_id,
            file_path=str(p),
            file_name=p.name,
            file_sha256=file_sha,
            file_size=0,
            extension=ext,
            mime_type=mime,
            magic_type=mt,
            shannon_entropy=0.0,
            sample_entropy=0.0,
            text_ratio=0.0,
            printable_ratio=0.0,
            newline_frequency=0.0,
            unique_byte_count=0,
            byte_dist_max_freq=0.0,
            byte_dist_std=0.0,
            byte_distribution_top16="{}",
            repetition_score=0.0,
            chunk_count=0,
            chunk_entropy_mean=0.0,
            chunk_entropy_std=0.0,
            chunk_entropy_min=0.0,
            chunk_entropy_max=0.0,
        )

    shannon = _entropy_from_counts(byte_counts, total_read)
    sample_bytes = bytes(sample_buf)
    sample_ent = _entropy_from_counts(Counter(sample_bytes), len(sample_bytes))
    freqs = [c / total_read for c in byte_counts]
    unique_bytes = sum(1 for c in byte_counts if c > 0)
    top16 = sorted(
        ((b, round(freqs[b], 6)) for b in range(256) if byte_counts[b] > 0),
        key=lambda kv: -kv[1],
    )[:16]
    top16_json = json.dumps({str(k): v for k, v in top16}, separators=(",", ":"))

    c_mean = statistics.fmean(chunk_entropies)
    c_std = statistics.pstdev(chunk_entropies) if len(chunk_entropies) > 1 else 0.0

    # Phase 18 character distribution & structural metrics
    alpha_cnt = sum(byte_counts[b] for b in range(65, 91)) + sum(
        byte_counts[b] for b in range(97, 123)
    )
    digit_cnt = sum(byte_counts[b] for b in range(48, 58))
    ws_cnt = sum(byte_counts[b] for b in (9, 10, 11, 12, 13, 32))
    punct_cnt = max(0, printable_count - alpha_cnt - digit_cnt - byte_counts[32])
    null_cnt = byte_counts[0]
    text_ratio_val = text_char_count / total_read
    is_text = (null_cnt == 0) and (text_ratio_val >= 0.75) and (shannon < 7.5)
    avg_line_len = (total_read / newline_count) if newline_count > 0 else float(total_read)

    # Sampled bigram uniqueness ratio (n-gram compressibility indicator)
    bigram_unique_ratio = 0.0
    if len(sample_bytes) >= 4:
        step_bg = max(1, (len(sample_bytes) - 2) // MAX_SAMPLE_WINDOWS)
        bgs: set[bytes] = set()
        bg_total = 0
        for i in range(0, len(sample_bytes) - 1, step_bg):
            bgs.add(sample_bytes[i : i + 2])
            bg_total += 1
        bigram_unique_ratio = round(len(bgs) / max(1, bg_total), 6)

    return ContentFeatures(
        dataset_id=dataset_id,
        file_path=str(p),
        file_name=p.name,
        file_sha256=file_sha,
        file_size=file_size,
        extension=ext,
        mime_type=mime,
        magic_type=mt,
        shannon_entropy=round(shannon, 6),
        sample_entropy=round(sample_ent, 6),
        text_ratio=round(text_ratio_val, 6),
        printable_ratio=round(printable_count / total_read, 6),
        newline_frequency=round(newline_count / total_read, 6),
        unique_byte_count=unique_bytes,
        byte_dist_max_freq=round(max(freqs), 6),
        byte_dist_std=round(statistics.pstdev(freqs), 6),
        byte_distribution_top16=top16_json,
        repetition_score=_byte_repetition_score(sample_bytes),
        chunk_count=len(chunk_entropies),
        chunk_entropy_mean=round(c_mean, 6),
        chunk_entropy_std=round(c_std, 6),
        chunk_entropy_min=round(min(chunk_entropies), 6),
        chunk_entropy_max=round(max(chunk_entropies), 6),
        alpha_ratio=round(alpha_cnt / total_read, 6),
        digit_ratio=round(digit_cnt / total_read, 6),
        whitespace_ratio=round(ws_cnt / total_read, 6),
        punctuation_ratio=round(punct_cnt / total_read, 6),
        null_byte_ratio=round(null_cnt / total_read, 6),
        is_likely_text=is_text,
        avg_line_length=round(avg_line_len, 2),
        bigram_unique_ratio=bigram_unique_ratio,
        byte_entropy_ratio_to_max=round(shannon / 8.0, 6),
    )


def extract_directory_features(
    root_dir: str | Path,
    *,
    dataset_id: str,
    chunk_size: int = DEFAULT_STREAM_CHUNK,
    sample_size: int = DEFAULT_SAMPLE_BYTES,
) -> list[ContentFeatures]:
    """Recursively extract features for all regular files under root_dir."""
    root = Path(root_dir)
    if not root.is_dir():
        raise NotADirectoryError(f"Directory not found: '{root}'.")
    rows: list[ContentFeatures] = []
    for file_path in sorted(p for p in root.rglob("*") if p.is_file()):
        rows.append(
            extract_file_features(
                file_path,
                dataset_id=dataset_id,
                chunk_size=chunk_size,
                sample_size=sample_size,
            )
        )
    return rows


def save_features_csv(rows: list[ContentFeatures], output_path: str | Path) -> Path:
    """Atomically write extracted features to CSV."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(ContentFeatures.__dataclass_fields__.keys())
    import io

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row.to_dict())
    return write_bytes_atomic(target, buf.getvalue().encode("utf-8"), overwrite=True)


def load_features_csv(path: str | Path) -> list[dict[str, Any]]:
    """Load extracted feature rows from CSV with numeric type coercion."""
    p = Path(path)
    int_fields = {"file_size", "unique_byte_count", "chunk_count"}
    float_fields = {
        "shannon_entropy",
        "sample_entropy",
        "text_ratio",
        "printable_ratio",
        "newline_frequency",
        "byte_dist_max_freq",
        "byte_dist_std",
        "repetition_score",
        "chunk_entropy_mean",
        "chunk_entropy_std",
        "chunk_entropy_min",
        "chunk_entropy_max",
        "alpha_ratio",
        "digit_ratio",
        "whitespace_ratio",
        "punctuation_ratio",
        "null_byte_ratio",
        "avg_line_length",
        "bigram_unique_ratio",
        "byte_entropy_ratio_to_max",
    }
    rows: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8", newline="") as fp:
        for row in csv.DictReader(fp):
            parsed: dict[str, Any] = dict(row)
            for k in int_fields:
                parsed[k] = int(parsed[k]) if parsed.get(k) not in (None, "") else 0
            for k in float_fields:
                parsed[k] = float(parsed[k]) if parsed.get(k) not in (None, "") else 0.0
            rows.append(parsed)
    return rows
