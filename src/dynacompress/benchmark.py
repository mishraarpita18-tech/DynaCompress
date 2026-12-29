"""Reproducible benchmark runner across TXT, JSON, CSV, LOG, and Binary payloads."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .codecs import available_codecs
from .engine import compress_file, decompress_file


@dataclass(frozen=True)
class BenchmarkRow:
    """Measured compression benchmark result for a single file type and codec."""

    file_type: str
    codec: str
    level: int
    orig_bytes: int
    compressed_bytes: int
    ratio: float
    compress_ms: float
    decompress_ms: float
    roundtrip_ok: bool


def _generate_corpus(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}

    txt = root / "sample.txt"
    txt.write_text(
        (
            "DynaCompress evaluates Shannon entropy, MIME hints, and printable ASCII ratios "
            "to choose an optimal lossless compression codec automatically.\n"
        )
        * 1200,
        encoding="utf-8",
    )
    files["TXT"] = txt

    jsn = root / "sample.json"
    records = [
        {
            "id": i,
            "service": "api-gateway",
            "region": "ap-south-1" if i % 2 == 0 else "us-east-1",
            "status": 200 if i % 7 != 0 else 503,
            "latency_ms": round(12.5 + (i % 40) * 1.25, 2),
        }
        for i in range(1500)
    ]
    jsn.write_text(json.dumps(records, indent=2), encoding="utf-8")
    files["JSON"] = jsn

    csv_p = root / "sample.csv"
    lines = ["timestamp,user_id,action,sku,price_usd,status\n"]
    for i in range(3000):
        lines.append(
            f"2026-12-29T10:{i % 60:02d}:00Z,U{i % 250:04d},view,SKU-{i % 120:03d},19.99,ok\n"
        )
    csv_p.write_text("".join(lines), encoding="utf-8")
    files["CSV"] = csv_p

    log_p = root / "sample.log"
    log_lines = [
        f"2026-12-29 10:{i % 60:02d}:{i % 60:02d} INFO worker-{i % 8} "
        f"processed request_id=req-{i:06d} status=200 bytes={512 + (i % 1024)}\n"
        for i in range(2500)
    ]
    log_p.write_text("".join(log_lines), encoding="utf-8")
    files["LOG"] = log_p

    bin_p = root / "sample.bin"
    bin_p.write_bytes(os.urandom(200_000))
    files["Binary"] = bin_p

    return files


def run_benchmarks(codecs: tuple[str, ...] | None = None) -> list[BenchmarkRow]:
    """Run real compression/decompression benchmarks on synthetic payloads."""
    avail = available_codecs()
    targets = codecs or tuple(c for c in ("zstd", "gzip", "bz2", "lzma", "brotli") if avail.get(c))
    rows: list[BenchmarkRow] = []

    with tempfile.TemporaryDirectory(prefix="dfc_bench_") as tmp:
        root = Path(tmp)
        corpus = _generate_corpus(root)
        for file_type, src_path in corpus.items():
            orig_data = src_path.read_bytes()
            for codec_name in targets:
                out_path = root / f"{src_path.name}.{codec_name}.out"
                restored_path = root / f"{src_path.name}.{codec_name}.restored"

                t0 = time.perf_counter()
                man = compress_file(
                    src_path,
                    out_path,
                    codec=codec_name,
                    mode="balanced",
                    overwrite=True,
                    write_manifest=False,
                )
                comp_ms = (time.perf_counter() - t0) * 1000.0

                t1 = time.perf_counter()
                decompress_file(out_path, restored_path, codec=codec_name, overwrite=True)
                decomp_ms = (time.perf_counter() - t1) * 1000.0

                roundtrip_ok = restored_path.read_bytes() == orig_data
                rows.append(
                    BenchmarkRow(
                        file_type=file_type,
                        codec=codec_name,
                        level=man.level,
                        orig_bytes=man.orig_bytes,
                        compressed_bytes=man.out_bytes,
                        ratio=round(man.compression_ratio, 4),
                        compress_ms=round(comp_ms, 2),
                        decompress_ms=round(decomp_ms, 2),
                        roundtrip_ok=roundtrip_ok,
                    )
                )
    return rows


def main() -> None:
    """Print benchmark results as JSON."""
    rows = run_benchmarks()
    print(json.dumps([asdict(r) for r in rows], indent=2))


if __name__ == "__main__":
    main()
