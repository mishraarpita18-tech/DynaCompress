"""Training-data assembly, global dedup, Pareto labeling, quality audit, and safe splits."""

from __future__ import annotations

import csv
import io
import json
import math
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..security import write_bytes_atomic

NUMERIC_TRAINING_FIELDS = (
    "file_size",
    "shannon_entropy",
    "sample_entropy",
    "text_ratio",
    "printable_ratio",
    "newline_frequency",
    "unique_byte_count",
    "byte_dist_max_freq",
    "byte_dist_std",
    "repetition_score",
    "chunk_entropy_mean",
    "chunk_entropy_std",
    "compression_ratio",
    "compression_speed_mbps",
    "decompression_speed_mbps",
)


@dataclass(frozen=True)
class QualityReport:
    """Data quality & provenance audit summary over assembled training records."""

    total_records: int
    unique_files: int
    datasets: list[str]
    duplicate_count: int
    missing_value_records: int
    outlier_count: int
    pareto_optimal_count: int


def build_canonical_index(feature_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a global SHA-256 deduplicated canonical file index preserving provenance.

    Never deletes original files; maps each unique file SHA-256 to a canonical entry
    and records duplicate relationships across datasets/filenames.
    """
    by_sha: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in feature_rows:
        sha = str(row.get("file_sha256", "")).strip().lower()
        if sha:
            by_sha[sha].append(row)

    canonical_files: list[dict[str, Any]] = []
    duplicate_links: list[dict[str, Any]] = []

    for sha in sorted(by_sha):
        group = sorted(
            by_sha[sha],
            key=lambda r: (str(r.get("dataset_id", "")), str(r.get("file_path", ""))),
        )
        primary = group[0]
        canonical_files.append(
            {
                "canonical_sha256": sha,
                "canonical_dataset_id": str(primary.get("dataset_id", "")),
                "canonical_file_name": str(primary.get("file_name", "")),
                "canonical_file_path": str(primary.get("file_path", "")),
                "file_size": int(primary.get("file_size", 0)),
                "occurrence_count": len(group),
                "datasets_seen": sorted({str(g.get("dataset_id", "")) for g in group}),
            }
        )
        for dup in group[1:]:
            duplicate_links.append(
                {
                    "canonical_sha256": sha,
                    "primary_dataset_id": str(primary.get("dataset_id", "")),
                    "primary_file_name": str(primary.get("file_name", "")),
                    "duplicate_dataset_id": str(dup.get("dataset_id", "")),
                    "duplicate_file_name": str(dup.get("file_name", "")),
                    "duplicate_file_path": str(dup.get("file_path", "")),
                }
            )

    return {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "total_occurrences": sum(len(g) for g in by_sha.values()),
        "unique_canonical_files": len(canonical_files),
        "duplicate_occurrences": len(duplicate_links),
        "canonical_files": canonical_files,
        "duplicates": duplicate_links,
    }


def save_canonical_index(index: dict[str, Any], output_path: str | Path) -> Path:
    """Atomically write the canonical SHA-256 dataset index JSON."""
    payload = (json.dumps(index, indent=2) + "\n").encode("utf-8")
    return write_bytes_atomic(Path(output_path), payload, overwrite=True)


def is_pareto_optimal(candidate: dict[str, Any], peers: list[dict[str, Any]]) -> bool:
    """Return True if no peer dominates candidate on (ratio ↓, comp_speed ↑, decomp_speed ↑)."""
    c_r = float(candidate["compression_ratio"])
    c_cs = float(candidate["compression_speed_mbps"])
    c_ds = float(candidate["decompression_speed_mbps"])
    for p in peers:
        p_r = float(p["compression_ratio"])
        p_cs = float(p["compression_speed_mbps"])
        p_ds = float(p["decompression_speed_mbps"])
        no_worse = p_r <= c_r and p_cs >= c_cs and p_ds >= c_ds
        strictly_better = p_r < c_r or p_cs > c_cs or p_ds > c_ds
        if no_worse and strictly_better:
            return False
    return True


def _select_objective_winners(group: list[dict[str, Any]]) -> dict[str, tuple[str, int]]:
    """Choose best (codec, level) per mode (FAST, BALANCED, MAX, AUTO) for one file."""
    valid = [r for r in group if r.get("sha256_verified") is True]
    if not valid:
        return {}

    max_cs = max(float(r["compression_speed_mbps"]) for r in valid) or 1.0
    max_ds = max(float(r["decompression_speed_mbps"]) for r in valid) or 1.0
    min_r = min(float(r["compression_ratio"]) for r in valid)
    max_r = max(float(r["compression_ratio"]) for r in valid)
    r_span = max(1e-9, max_r - min_r)

    def norm_size_score(r: dict[str, Any]) -> float:
        return 1.0 - ((float(r["compression_ratio"]) - min_r) / r_span)

    def norm_speed_score(r: dict[str, Any]) -> float:
        return 0.7 * (float(r["compression_speed_mbps"]) / max_cs) + 0.3 * (
            float(r["decompression_speed_mbps"]) / max_ds
        )

    fast = max(valid, key=lambda r: float(r["compression_speed_mbps"]))
    max_c = min(valid, key=lambda r: (float(r["compression_ratio"]), float(r["compress_time_s"])))
    balanced = max(valid, key=lambda r: 0.5 * norm_size_score(r) + 0.5 * norm_speed_score(r))

    ent = float(valid[0].get("shannon_entropy", 0.0))
    if ent >= 7.75:
        auto = fast
    elif float(valid[0].get("text_ratio", 0.0)) >= 0.75:
        auto = balanced
    else:
        auto = max(valid, key=lambda r: 0.6 * norm_size_score(r) + 0.4 * norm_speed_score(r))

    return {
        "FAST": (str(fast["codec"]), int(fast["level"])),
        "BALANCED": (str(balanced["codec"]), int(balanced["level"])),
        "MAX": (str(max_c["codec"]), int(max_c["level"])),
        "AUTO": (str(auto["codec"]), int(auto["level"])),
    }


def build_training_records(
    feature_rows: list[dict[str, Any]],
    benchmark_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join content features with verified benchmark rows & multi-objective strategy labels."""
    feat_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for feat in feature_rows:
        key = (str(feat["dataset_id"]), str(feat["file_sha256"]))
        feat_by_key.setdefault(key, feat)

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for bench in benchmark_rows:
        if bench.get("sha256_verified") is not True:
            continue
        key = (str(bench["dataset_id"]), str(bench["file_sha256"]))
        feat = feat_by_key.get(key)
        if feat is None:
            continue
        merged: dict[str, Any] = {
            **feat,
            "codec": bench["codec"],
            "level": int(bench["level"]),
            "compressed_bytes": int(bench["compressed_bytes"]),
            "compression_ratio": float(bench["compression_ratio"]),
            "compress_time_s": float(bench["compress_time_s"]),
            "decompress_time_s": float(bench["decompress_time_s"]),
            "compression_speed_mbps": float(bench["compression_speed_mbps"]),
            "decompression_speed_mbps": float(bench["decompression_speed_mbps"]),
            "peak_memory_bytes": int(bench.get("peak_memory_bytes", 0)),
            "cpu_utilization_pct": float(bench.get("cpu_utilization_pct", 0.0)),
            "sha256_verified": True,
            "hardware": bench.get("hardware", {}),
            "benchmark_profile": str(bench.get("benchmark_profile", "unknown")),
            "provenance_dataset_id": str(bench["dataset_id"]),
            "provenance_file_sha256": str(bench["file_sha256"]),
        }
        grouped[key].append(merged)

    records: list[dict[str, Any]] = []
    for key in sorted(grouped):
        group = grouped[key]
        winners = _select_objective_winners(group)
        for rec in group:
            rec["is_pareto_optimal"] = is_pareto_optimal(rec, group)
            pair = (str(rec["codec"]), int(rec["level"]))
            rec["is_best_fast"] = winners.get("FAST") == pair
            rec["is_best_balanced"] = winners.get("BALANCED") == pair
            rec["is_best_max"] = winners.get("MAX") == pair
            rec["is_best_auto"] = winners.get("AUTO") == pair
            rec["optimal_modes"] = [m for m, win_pair in winners.items() if win_pair == pair]
            records.append(rec)
    return records


def deduplicate_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Remove duplicate (file_sha256, codec, level) records globally across datasets."""
    seen: set[tuple[str, str, int]] = set()
    unique: list[dict[str, Any]] = []
    dups = 0
    for rec in sorted(
        records,
        key=lambda r: (
            str(r.get("dataset_id", "")),
            str(r.get("file_sha256", "")),
            str(r.get("codec", "")),
            int(r.get("level", -1)),
        ),
    ):
        key = (
            str(rec.get("file_sha256", "")),
            str(rec.get("codec", "")),
            int(rec.get("level", -1)),
        )
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        unique.append(rec)
    return unique, dups


def detect_outliers_iqr(records: list[dict[str, Any]], field: str = "compression_ratio") -> int:
    """Count IQR-based statistical outliers for a numeric field."""
    vals = [
        float(r[field])
        for r in records
        if isinstance(r.get(field), (int, float)) and not math.isnan(float(r[field]))
    ]
    if len(vals) < 4:
        return 0
    qs = statistics.quantiles(vals, n=4)
    q1, q3 = qs[0], qs[2]
    iqr = q3 - q1
    if iqr == 0:
        return 0
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return sum(1 for v in vals if v < low or v > high)


def validate_training_quality(
    records: list[dict[str, Any]],
    *,
    failed_runs: int = 0,
    canonical_index: dict[str, Any] | None = None,
) -> QualityReport:
    """Audit duplicates, missing/NaN numeric values, outliers, and provenance coverage."""
    _deduped, dup_count = deduplicate_records(records)
    missing_recs = 0
    for rec in records:
        bad = False
        for f in NUMERIC_TRAINING_FIELDS:
            v = rec.get(f)
            if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
                bad = True
                break
        if bad:
            missing_recs += 1

    unique_files = len({str(r.get("file_sha256", "")) for r in records})
    datasets = sorted({str(r.get("dataset_id", "")) for r in records})
    outliers = detect_outliers_iqr(records, field="compression_ratio")
    pareto_n = sum(1 for r in records if r.get("is_pareto_optimal"))
    _ = (failed_runs, canonical_index)

    return QualityReport(
        total_records=len(records),
        unique_files=unique_files,
        datasets=datasets,
        duplicate_count=dup_count,
        missing_value_records=missing_recs,
        outlier_count=outliers,
        pareto_optimal_count=pareto_n,
    )


def detailed_quality_dict(
    records: list[dict[str, Any]],
    *,
    splits: dict[str, list[dict[str, Any]]],
    failed_runs: int = 0,
    canonical_index: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Produce expanded Phase 17 data_quality_report.json dictionary."""
    base = validate_training_quality(records)
    codec_dist = dict(sorted(Counter(str(r.get("codec", "")) for r in records).items()))
    ds_dist = dict(sorted(Counter(str(r.get("dataset_id", "")) for r in records).items()))
    ext_dist = dict(
        sorted(Counter(str(r.get("extension", "") or "<none>") for r in records).items())
    )
    train_shas = {str(r["file_sha256"]) for r in splits.get("train", [])}
    val_shas = {str(r["file_sha256"]) for r in splits.get("val", [])}
    test_shas = {str(r["file_sha256"]) for r in splits.get("test", [])}
    overlap_found = bool(
        (train_shas & val_shas) or (train_shas & test_shas) or (val_shas & test_shas)
    )
    return {
        **asdict(base),
        "failed_benchmark_runs": failed_runs,
        "canonical_unique_files": (
            canonical_index["unique_canonical_files"]
            if canonical_index is not None
            else base.unique_files
        ),
        "canonical_duplicate_files": (
            canonical_index["duplicate_occurrences"] if canonical_index is not None else 0
        ),
        "codec_distribution": codec_dist,
        "dataset_distribution": ds_dist,
        "extension_distribution": ext_dist,
        "split_record_counts": {k: len(v) for k, v in splits.items()},
        "split_unique_file_counts": {
            "train": len(train_shas),
            "val": len(val_shas),
            "test": len(test_shas),
        },
        "cross_split_sha256_leakage_detected": overlap_found,
    }


def split_dataset_leakage_free(
    records: list[dict[str, Any]],
    *,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
) -> dict[str, list[dict[str, Any]]]:
    """Split canonically deduplicated records without cross-file or cross-dataset leakage."""
    deduped, _ = deduplicate_records(records)
    unique_datasets = sorted({str(r["dataset_id"]) for r in deduped})
    splits: dict[str, list[dict[str, Any]]] = {"train": [], "val": [], "test": []}

    if len(unique_datasets) >= 3:
        n = len(unique_datasets)
        n_train = max(1, int(n * train_ratio))
        n_val = max(1, int(n * val_ratio))
        if n_train + n_val >= n:
            n_train = max(1, n - 2)
            n_val = 1
        train_ids = set(unique_datasets[:n_train])
        val_ids = set(unique_datasets[n_train : n_train + n_val])
        for rec in deduped:
            ds = str(rec["dataset_id"])
            if ds in train_ids:
                splits["train"].append(rec)
            elif ds in val_ids:
                splits["val"].append(rec)
            else:
                splits["test"].append(rec)
        return splits

    unique_shas = sorted({str(r["file_sha256"]) for r in deduped})
    n = len(unique_shas)
    if n == 0:
        return splits
    n_train = max(1, int(round(n * train_ratio)))
    n_val = max(0, int(round(n * val_ratio)))
    if n >= 3 and n_train + n_val >= n:
        n_train = n - 2
        n_val = 1
    elif n == 2:
        n_train, n_val = 1, 0

    train_shas = set(unique_shas[:n_train])
    val_shas = set(unique_shas[n_train : n_train + n_val])
    for rec in deduped:
        sha = str(rec["file_sha256"])
        if sha in train_shas:
            splits["train"].append(rec)
        elif sha in val_shas:
            splits["val"].append(rec)
        else:
            splits["test"].append(rec)
    return splits


def _write_records_csv(records: list[dict[str, Any]], path: Path) -> Path:
    if not records:
        return write_bytes_atomic(path, b"", overwrite=True)
    flat_rows: list[dict[str, Any]] = []
    for r in records:
        row = dict(r)
        if isinstance(row.get("hardware"), dict):
            row["hardware"] = json.dumps(row["hardware"], sort_keys=True)
        if isinstance(row.get("optimal_modes"), list):
            row["optimal_modes"] = "|".join(row["optimal_modes"])
        flat_rows.append(row)
    fieldnames = sorted({k for row in flat_rows for k in row})
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in flat_rows:
        writer.writerow(row)
    return write_bytes_atomic(path, buf.getvalue().encode("utf-8"), overwrite=True)


def save_training_bundle(
    records: list[dict[str, Any]],
    output_dir: str | Path,
    prefix: str = "training",
    *,
    failed_runs: int = 0,
    canonical_index: dict[str, Any] | None = None,
) -> dict[str, Path]:
    """Save deduplicated training records (JSONL+CSV), splits, manifest, and quality report."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    deduped, _ = deduplicate_records(records)
    splits = split_dataset_leakage_free(deduped)
    quality = detailed_quality_dict(
        records,
        splits=splits,
        failed_runs=failed_runs,
        canonical_index=canonical_index,
    )

    paths: dict[str, Path] = {}
    all_body = "\n".join(json.dumps(r, sort_keys=True) for r in deduped)
    if deduped:
        all_body += "\n"

    all_path = out / f"{prefix}_training.jsonl"
    write_bytes_atomic(all_path, all_body.encode("utf-8"), overwrite=True)
    paths["all"] = all_path

    # Phase 17 canonical artifact names when building combined dataset.
    if prefix == "combined":
        c_jsonl = out / "compression_training_data.jsonl"
        c_csv = out / "compression_training_data.csv"
        c_manifest = out / "dataset_manifest.json"
        c_quality = out / "data_quality_report.json"

        write_bytes_atomic(c_jsonl, all_body.encode("utf-8"), overwrite=True)
        _write_records_csv(deduped, c_csv)
        write_bytes_atomic(
            c_quality,
            (json.dumps(quality, indent=2) + "\n").encode("utf-8"),
            overwrite=True,
        )
        manifest_payload = {
            "schema_version": "1.0",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "datasets": quality["datasets"],
            "total_verified_records": len(deduped),
            "unique_canonical_files": quality["canonical_unique_files"],
            "duplicate_files": quality["canonical_duplicate_files"],
            "failed_benchmark_runs": failed_runs,
            "artifacts": {
                "jsonl": str(c_jsonl),
                "csv": str(c_csv),
                "quality_report": str(c_quality),
                "train_split": str(out / f"{prefix}_train.jsonl"),
                "val_split": str(out / f"{prefix}_val.jsonl"),
                "test_split": str(out / f"{prefix}_test.jsonl"),
            },
        }
        write_bytes_atomic(
            c_manifest,
            (json.dumps(manifest_payload, indent=2) + "\n").encode("utf-8"),
            overwrite=True,
        )
        paths["compression_training_data_jsonl"] = c_jsonl
        paths["compression_training_data_csv"] = c_csv
        paths["dataset_manifest"] = c_manifest
        paths["data_quality_report"] = c_quality

    for split_name, rows in splits.items():
        sp = out / f"{prefix}_{split_name}.jsonl"
        body = "\n".join(json.dumps(r, sort_keys=True) for r in rows)
        if rows:
            body += "\n"
        write_bytes_atomic(sp, body.encode("utf-8"), overwrite=True)
        paths[split_name] = sp

    audit_path = out / f"{prefix}_quality_report.json"
    write_bytes_atomic(
        audit_path,
        (json.dumps(quality, indent=2) + "\n").encode("utf-8"),
        overwrite=True,
    )
    paths["quality_report"] = audit_path
    return paths
