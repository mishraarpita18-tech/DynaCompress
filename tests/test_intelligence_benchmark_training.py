"""Tests for benchmarking, training-data generation, Pareto labels, quality, and CLI."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dynacompress.cli import main
from dynacompress.intelligence.benchmarker import benchmark_file, load_observations_jsonl
from dynacompress.intelligence.features import extract_directory_features
from dynacompress.intelligence.training import (
    build_training_records,
    deduplicate_records,
    is_pareto_optimal,
    save_training_bundle,
    split_dataset_leakage_free,
    validate_training_quality,
)


def test_benchmark_training_pareto_and_quality(tmp_path: Path) -> None:
    ds_dir = tmp_path / "raw"
    ds_dir.mkdir()
    f_txt = ds_dir / "sample.txt"
    f_txt.write_text("repeated log line key=value\n" * 400, encoding="utf-8")
    f_bin = ds_dir / "noise.bin"
    f_bin.write_bytes(os.urandom(20_000))

    feats = extract_directory_features(ds_dir, dataset_id="mini_a", chunk_size=8192)
    levels = {"gzip": (1, 6), "zstd": (1, 6), "bz2": (1,), "lzma": (0,), "brotli": (1,)}

    obs_all = []
    fails_all = []
    for p in (f_txt, f_bin):
        obs, fails = benchmark_file(
            p,
            dataset_id="mini_a",
            codec_levels=levels,
            warmup_runs=1,
            measured_runs=1,
        )
        obs_all.extend(obs)
        fails_all.extend(fails)

    assert len(fails_all) == 0
    assert len(obs_all) == 2 * 7
    assert all(o.sha256_verified for o in obs_all)

    # Inject a failed unverified record -> must be excluded from training assembly.
    bench_dicts = [o.to_dict() for o in obs_all]
    bad = dict(bench_dicts[0], sha256_verified=False, codec="broken")
    bench_dicts.append(bad)

    feat_dicts = [f.to_dict() for f in feats]
    records = build_training_records(feat_dicts, bench_dicts)
    assert all(r["codec"] != "broken" for r in records)
    assert any(r["is_best_fast"] for r in records)
    assert any(r["is_best_balanced"] for r in records)
    assert any(r["is_best_max"] for r in records)
    assert any(r["is_best_auto"] for r in records)
    assert any(r["is_pareto_optimal"] for r in records)

    # Deduplication and missing value checks.
    dup_records, dup_n = deduplicate_records(records + [records[0]])
    assert dup_n == 1
    assert len(dup_records) == len(records)

    q = validate_training_quality(records + [records[0]])
    assert q.duplicate_count == 1
    assert q.missing_value_records == 0

    # File-level leakage-free split (only 1 dataset -> group by file_sha256).
    splits = split_dataset_leakage_free(records)
    train_shas = {r["file_sha256"] for r in splits["train"]}
    test_shas = {r["file_sha256"] for r in splits["test"]}
    assert train_shas.isdisjoint(test_shas)

    # Save bundle writes all expected files.
    paths = save_training_bundle(records, tmp_path / "out", prefix="mini_a")
    assert all(p.is_file() for p in paths.values())


def test_dataset_level_split_and_pareto() -> None:
    peers = [
        {
            "compression_ratio": 0.3,
            "compression_speed_mbps": 100.0,
            "decompression_speed_mbps": 200.0,
        },
        {
            "compression_ratio": 0.2,
            "compression_speed_mbps": 50.0,
            "decompression_speed_mbps": 150.0,
        },
        {
            "compression_ratio": 0.4,
            "compression_speed_mbps": 80.0,
            "decompression_speed_mbps": 180.0,
        },
    ]
    assert is_pareto_optimal(peers[0], peers) is True
    assert is_pareto_optimal(peers[1], peers) is True
    assert is_pareto_optimal(peers[2], peers) is False

    multi_ds = [
        {"dataset_id": f"ds{i}", "file_sha256": f"sha{i}", "codec": "zstd", "level": 3}
        for i in range(4)
    ]
    splits = split_dataset_leakage_free(multi_ds)
    train_ds = {r["dataset_id"] for r in splits["train"]}
    val_ds = {r["dataset_id"] for r in splits["val"]}
    test_ds = {r["dataset_id"] for r in splits["test"]}
    assert train_ds.isdisjoint(val_ds)
    assert train_ds.isdisjoint(test_ds)
    assert val_ds.isdisjoint(test_ds)


def test_cli_dataset_and_benchmark_commands(tmp_path: Path, capsys) -> None:
    ds_root = tmp_path / "datasets"
    meta_dir = ds_root / "metadata"
    raw_dir = ds_root / "raw" / "tiny" / "files"
    meta_dir.mkdir(parents=True)
    raw_dir.mkdir(parents=True)
    (raw_dir / "log.txt").write_text("INFO test line\n" * 100, encoding="utf-8")

    reg = {
        "schema_version": "1.0",
        "datasets": [
            {
                "id": "tiny",
                "name": "Tiny",
                "official_source": "https://example.com",
                "description": "Tiny fixture",
                "file_categories": ["logs"],
                "license": "MIT",
                "attribution_requirements": "none",
                "download_instructions": "none",
                "status": "registered",
            }
        ],
    }
    (meta_dir / "registry.json").write_text(json.dumps(reg), encoding="utf-8")

    assert main(["dataset", "list", "--datasets-dir", str(ds_root)]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed[0]["id"] == "tiny"
    assert listed[0]["status"] == "downloaded"

    assert main(["dataset", "info", "tiny", "--datasets-dir", str(ds_root)]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["name"] == "Tiny"

    assert (
        main(
            [
                "benchmark",
                "dataset",
                "tiny",
                "--datasets-dir",
                str(ds_root),
                "--warmup",
                "0",
                "--repeats",
                "1",
            ]
        )
        == 0
    )
    bm = json.loads(capsys.readouterr().out)
    assert bm["verified_observations"] > 0
    assert len(load_observations_jsonl(bm["benchmarks_jsonl"])) == bm["verified_observations"]

    assert (
        main(
            [
                "dataset",
                "build-training-data",
                "--dataset",
                "tiny",
                "--datasets-dir",
                str(ds_root),
            ]
        )
        == 0
    )
    built = json.loads(capsys.readouterr().out)
    assert built["records"] == bm["verified_observations"]
