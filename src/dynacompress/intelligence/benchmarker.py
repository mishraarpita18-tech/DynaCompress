"""Multi-level codec benchmark engine with separated timing/memory passes and resume."""

from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import statistics
import tempfile
import time
import tracemalloc
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..codecs import available_codecs, get_codec
from ..security import DecompressionGuard, sha256_file, write_bytes_atomic

DEFAULT_CODEC_LEVELS: dict[str, tuple[int, ...]] = {
    "gzip": (1, 6, 9),
    "bz2": (1, 6, 9),
    "lzma": (0, 3, 6),
    "zstd": (1, 3, 6, 9, 15),
    "brotli": (1, 4, 6, 9),
}


@dataclass(frozen=True)
class HardwareInfo:
    """Host hardware, runtime, and dependency version metadata."""

    platform: str
    machine: str
    processor: str
    cpu_count: int
    python_version: str
    dependency_versions: dict[str, str]


@dataclass(frozen=True)
class BenchmarkObservation:
    """Verified benchmark measurement for a single (dataset, file, codec, level)."""

    dataset_id: str
    file_path: str
    file_name: str
    file_sha256: str
    codec: str
    level: int
    orig_bytes: int
    compressed_bytes: int
    compression_ratio: float
    compress_time_s: float
    decompress_time_s: float
    compression_speed_mbps: float
    decompression_speed_mbps: float
    peak_memory_bytes: int
    cpu_utilization_pct: float
    warmup_runs: int
    measured_runs: int
    sha256_verified: bool
    timestamp_utc: str
    hardware: dict[str, Any]
    benchmark_profile: str = "full_18"

    def to_dict(self) -> dict[str, Any]:
        """Serialize observation to JSON-compatible dictionary."""
        return asdict(self)


def _pkg_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def collect_hardware_info() -> HardwareInfo:
    """Capture consistent host runtime, hardware, and codec library versions."""
    return HardwareInfo(
        platform=platform.platform(),
        machine=platform.machine(),
        processor=platform.processor() or "unknown",
        cpu_count=os.cpu_count() or 1,
        python_version=platform.python_version(),
        dependency_versions={
            "dynacompress": _pkg_version("dynacompress"),
            "zstandard": _pkg_version("zstandard"),
            "brotli": _pkg_version("brotli"),
            "gzip": "stdlib",
            "bz2": "stdlib",
            "lzma": "stdlib",
        },
    )


def _run_timed_pass(
    src_path: Path,
    codec_name: str,
    level: int,
    orig_sha: str,
    orig_size: int,
    work_dir: Path,
) -> tuple[int, float, float, float, bool]:
    """Execute one uninstrumented compress+decompress+SHA-256 pass for clean timing."""
    codec = get_codec(codec_name)
    comp_path = work_dir / f"t_{codec_name}_{level}.cmp"
    rest_path = work_dir / f"t_{codec_name}_{level}.out"

    try:
        t_wall0 = time.perf_counter()
        t_cpu0 = time.process_time()
        with src_path.open("rb") as fi, comp_path.open("wb") as fo:
            codec.compress_stream(fi, fo, level=level)
        comp_wall = max(1e-9, time.perf_counter() - t_wall0)
        comp_cpu = max(0.0, time.process_time() - t_cpu0)
        comp_bytes = comp_path.stat().st_size

        t_dec0 = time.perf_counter()
        guard = DecompressionGuard(input_bytes=max(1, comp_bytes))
        with comp_path.open("rb") as fi, rest_path.open("wb") as fo:
            codec.decompress_stream(fi, fo, guard=guard)
        decomp_wall = max(1e-9, time.perf_counter() - t_dec0)

        verified = rest_path.stat().st_size == orig_size and sha256_file(rest_path) == orig_sha
        cpu_pct = min(100.0 * (os.cpu_count() or 1), (comp_cpu / comp_wall) * 100.0)
        return comp_bytes, comp_wall, decomp_wall, cpu_pct, verified
    finally:
        comp_path.unlink(missing_ok=True)
        rest_path.unlink(missing_ok=True)


def _measure_peak_memory(
    src_path: Path,
    codec_name: str,
    level: int,
    work_dir: Path,
) -> int:
    """Measure Python peak traced memory in a separate pass so timing is unaffected."""
    codec = get_codec(codec_name)
    comp_path = work_dir / f"m_{codec_name}_{level}.cmp"
    rest_path = work_dir / f"m_{codec_name}_{level}.out"
    tracemalloc.start()
    try:
        with src_path.open("rb") as fi, comp_path.open("wb") as fo:
            codec.compress_stream(fi, fo, level=level)
        comp_bytes = comp_path.stat().st_size
        guard = DecompressionGuard(input_bytes=max(1, comp_bytes))
        with comp_path.open("rb") as fi, rest_path.open("wb") as fo:
            codec.decompress_stream(fi, fo, guard=guard)
        _current, peak_mem = tracemalloc.get_traced_memory()
        return int(peak_mem)
    finally:
        tracemalloc.stop()
        comp_path.unlink(missing_ok=True)
        rest_path.unlink(missing_ok=True)


def _obs_key(
    dataset_id: str, file_sha256: str, codec: str, level: int
) -> tuple[str, str, str, int]:
    return (dataset_id, file_sha256, codec, int(level))


def benchmark_file(
    file_path: str | Path,
    *,
    dataset_id: str,
    codec_levels: dict[str, tuple[int, ...]] | None = None,
    warmup_runs: int = 1,
    measured_runs: int = 2,
    hardware: HardwareInfo | None = None,
    existing_keys: set[tuple[str, str, str, int]] | None = None,
    measure_memory: bool = True,
    benchmark_profile: str = "full_18",
) -> tuple[list[BenchmarkObservation], list[dict[str, Any]]]:
    """Benchmark a single file across codecs/levels with separated timing & memory passes.

    Returns (verified_observations, failed_runs). Failed or unverified runs are
    never included in verified_observations. Already-completed keys in existing_keys
    are skipped cleanly for resumable execution.
    """
    src = Path(file_path)
    if not src.is_file():
        raise FileNotFoundError(f"Benchmark file not found: '{src}'.")
    if measured_runs < 1:
        raise ValueError("measured_runs must be >= 1.")

    hw = hardware or collect_hardware_info()
    hw_dict = asdict(hw)
    orig_size = src.stat().st_size
    orig_sha = sha256_file(src)
    avail = available_codecs()
    matrix = codec_levels or DEFAULT_CODEC_LEVELS
    skip_keys = existing_keys or set()

    observations: list[BenchmarkObservation] = []
    failures: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="dfc_intel_bench_") as tmp:
        work_dir = Path(tmp)
        for codec_name, levels in matrix.items():
            if not avail.get(codec_name, False):
                failures.append(
                    {
                        "dataset_id": dataset_id,
                        "file_path": str(src),
                        "file_sha256": orig_sha,
                        "codec": codec_name,
                        "level": None,
                        "error": f"Codec '{codec_name}' is not installed/available.",
                    }
                )
                continue
            for level in levels:
                if _obs_key(dataset_id, orig_sha, codec_name, level) in skip_keys:
                    continue
                try:
                    # Warm-up runs (discarded from timing statistics).
                    for _ in range(max(0, warmup_runs)):
                        _cb, _cw, _dw, _cp, ok = _run_timed_pass(
                            src, codec_name, level, orig_sha, orig_size, work_dir
                        )
                        if not ok:
                            raise RuntimeError("SHA-256 verification failed during warm-up.")

                    comp_sizes: list[int] = []
                    comp_times: list[float] = []
                    decomp_times: list[float] = []
                    cpu_pcts: list[float] = []

                    for _ in range(measured_runs):
                        cb, cw, dw, cp, ok = _run_timed_pass(
                            src, codec_name, level, orig_sha, orig_size, work_dir
                        )
                        if not ok:
                            raise RuntimeError("SHA-256 verification failed after decompression.")
                        comp_sizes.append(cb)
                        comp_times.append(cw)
                        decomp_times.append(dw)
                        cpu_pcts.append(cp)

                    # Separate memory measurement pass (does not distort timing above).
                    peak_mem = (
                        _measure_peak_memory(src, codec_name, level, work_dir)
                        if measure_memory
                        else 0
                    )

                    med_comp_size = int(statistics.median(comp_sizes))
                    med_comp_t = float(statistics.median(comp_times))
                    med_decomp_t = float(statistics.median(decomp_times))
                    size_mib = orig_size / (1024.0 * 1024.0)
                    ratio = (med_comp_size / orig_size) if orig_size > 0 else 0.0

                    observations.append(
                        BenchmarkObservation(
                            dataset_id=dataset_id,
                            file_path=str(src),
                            file_name=src.name,
                            file_sha256=orig_sha,
                            codec=codec_name,
                            level=level,
                            orig_bytes=orig_size,
                            compressed_bytes=med_comp_size,
                            compression_ratio=round(ratio, 6),
                            compress_time_s=round(med_comp_t, 6),
                            decompress_time_s=round(med_decomp_t, 6),
                            compression_speed_mbps=round(size_mib / max(1e-9, med_comp_t), 4),
                            decompression_speed_mbps=round(size_mib / max(1e-9, med_decomp_t), 4),
                            peak_memory_bytes=peak_mem,
                            cpu_utilization_pct=round(float(statistics.median(cpu_pcts)), 2),
                            warmup_runs=max(0, warmup_runs),
                            measured_runs=measured_runs,
                            sha256_verified=True,
                            timestamp_utc=datetime.now(timezone.utc).isoformat(),
                            hardware=hw_dict,
                            benchmark_profile=benchmark_profile,
                        )
                    )
                except Exception as exc:
                    failures.append(
                        {
                            "dataset_id": dataset_id,
                            "file_path": str(src),
                            "file_sha256": orig_sha,
                            "codec": codec_name,
                            "level": level,
                            "error": str(exc),
                            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                        }
                    )

    return observations, failures


def benchmark_directory(
    root_dir: str | Path,
    *,
    dataset_id: str,
    codec_levels: dict[str, tuple[int, ...]] | None = None,
    warmup_runs: int = 1,
    measured_runs: int = 2,
    resume_jsonl: str | Path | None = None,
    failures_jsonl: str | Path | None = None,
    measure_memory: bool = True,
) -> tuple[list[BenchmarkObservation], list[dict[str, Any]]]:
    """Benchmark all regular files under root_dir with optional incremental resume."""
    root = Path(root_dir)
    if not root.is_dir():
        raise NotADirectoryError(f"Directory not found: '{root}'.")

    hw = collect_hardware_info()
    prior_dicts: list[dict[str, Any]] = []
    existing_keys: set[tuple[str, str, str, int]] = set()
    if resume_jsonl is not None:
        rp = Path(resume_jsonl)
        if rp.is_file():
            prior_dicts = load_observations_jsonl(rp)
            for row in prior_dicts:
                if row.get("sha256_verified") is True:
                    existing_keys.add(
                        _obs_key(
                            str(row["dataset_id"]),
                            str(row["file_sha256"]),
                            str(row["codec"]),
                            int(row["level"]),
                        )
                    )

    new_obs: list[BenchmarkObservation] = []
    all_fail: list[dict[str, Any]] = []
    out_path = Path(resume_jsonl) if resume_jsonl is not None else None
    fail_path = Path(failures_jsonl) if failures_jsonl is not None else None

    for p in sorted(f for f in root.rglob("*") if f.is_file()):
        obs, fails = benchmark_file(
            p,
            dataset_id=dataset_id,
            codec_levels=codec_levels,
            warmup_runs=warmup_runs,
            measured_runs=measured_runs,
            hardware=hw,
            existing_keys=existing_keys,
            measure_memory=measure_memory,
        )
        new_obs.extend(obs)
        all_fail.extend(fails)
        for o in obs:
            existing_keys.add(_obs_key(o.dataset_id, o.file_sha256, o.codec, o.level))
        # Incremental checkpoint after each file so interrupted runs resume safely.
        if out_path is not None and (obs or prior_dicts):
            _save_mixed_jsonl(prior_dicts + [o.to_dict() for o in new_obs], out_path)
        if fail_path is not None and all_fail:
            _save_mixed_jsonl(all_fail, fail_path)

    fields = BenchmarkObservation.__dataclass_fields__
    return [
        BenchmarkObservation(**{k: v for k, v in r.items() if k in fields})
        for r in (prior_dicts + [o.to_dict() for o in new_obs])
    ], all_fail


def _save_mixed_jsonl(rows: list[dict[str, Any]], output_path: Path) -> Path:
    lines = [json.dumps(r, sort_keys=True) for r in rows]
    payload = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
    return write_bytes_atomic(output_path, payload, overwrite=True)


def save_observations_jsonl(
    observations: list[BenchmarkObservation], output_path: str | Path
) -> Path:
    """Atomically write benchmark observations as JSONL."""
    target = Path(output_path)
    return _save_mixed_jsonl([obs.to_dict() for obs in observations], target)


def load_observations_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Read JSONL benchmark observation records."""
    p = Path(path)
    if not p.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out
