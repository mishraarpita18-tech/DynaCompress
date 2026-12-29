"""Command-line interface (`dfc`) for DynaCompress."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence

from . import __version__
from .codecs import available_codecs
from .dictionary import train_dictionary
from .engine import (
    archive_folder,
    compress_file,
    compress_ndjson,
    decompress_file,
    extract_archive,
    verify_manifest,
)
from .exceptions import DynaCompressError
from .intelligence import (
    DEFAULT_DATASETS_DIR,
    benchmark_directory,
    build_canonical_index,
    build_training_records,
    download_dataset,
    ensure_dataset_dirs,
    extract_directory_features,
    load_features_csv,
    load_observations_jsonl,
    load_registry,
    save_canonical_index,
    save_features_csv,
    save_observations_jsonl,
    save_training_bundle,
)
from .strategy import VALID_CODECS, VALID_MODES, choose_strategy


def build_parser() -> argparse.ArgumentParser:
    """Construct the `dfc` argument parser."""
    parser = argparse.ArgumentParser(
        prog="dfc",
        description="DynaCompress — smart content-aware lossless file compression utility.",
    )
    parser.add_argument("--version", action="version", version=f"dynacompress {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # compress
    p_comp = sub.add_parser("compress", help="Compress a single file with auto or chosen codec.")
    p_comp.add_argument("path", help="Source file path.")
    p_comp.add_argument("-o", "--output", help="Optional output file path.")
    p_comp.add_argument("--mode", choices=VALID_MODES, default="auto", help="Strategy mode.")
    p_comp.add_argument("--codec", choices=VALID_CODECS, help="Force a specific codec.")
    p_comp.add_argument("--level", type=int, help="Override compression level.")
    p_comp.add_argument("--chunk-size", type=int, help="Stream/frame chunk size in bytes.")
    p_comp.add_argument("--threads", type=int, default=1, help="Worker thread count.")
    p_comp.add_argument(
        "--parallel",
        action="store_true",
        help="Enable parallel independent zstd frames when threads > 1.",
    )
    p_comp.add_argument("--dict", dest="dict_path", help="Path to Zstandard .dict file.")
    p_comp.add_argument("--overwrite", action="store_true", help="Allow overwriting outputs.")
    p_comp.add_argument(
        "--no-manifest", action="store_true", help="Skip writing .dfc.json manifest."
    )
    p_comp.add_argument(
        "--strategy",
        choices=("rule-based", "ml-experimental"),
        default="rule-based",
        help="Strategy engine (default: rule-based; ml-experimental is opt-in with fallback).",
    )
    p_comp.add_argument(
        "--ml-diagnostics",
        action="store_true",
        help="Print structured JSON diagnostics when using --strategy ml-experimental.",
    )

    # decompress
    p_dec = sub.add_parser("decompress", help="Safely decompress a file.")
    p_dec.add_argument("path", help="Compressed file path.")
    p_dec.add_argument("-o", "--output", help="Optional destination path.")
    p_dec.add_argument("--codec", choices=VALID_CODECS, help="Explicit codec override.")
    p_dec.add_argument("--dict", dest="dict_path", help="Path to Zstandard .dict file.")
    p_dec.add_argument("--overwrite", action="store_true", help="Allow overwriting output.")

    # verify
    p_ver = sub.add_parser(
        "verify", help="Round-trip verify an artifact via its .dfc.json manifest."
    )
    p_ver.add_argument("manifest", help="Path to .dfc.json manifest file.")
    p_ver.add_argument("--dict", dest="dict_path", help="Path to Zstandard .dict file if required.")

    # train-dict
    p_dict = sub.add_parser("train-dict", help="Train a Zstandard dictionary from sample files.")
    p_dict.add_argument(
        "--glob", default="samples/*.log", help="Glob pattern for training samples."
    )
    p_dict.add_argument("--root", default=".", help="Root directory for glob matching.")
    p_dict.add_argument(
        "--size", type=int, default=112 * 1024, help="Target dictionary size (bytes)."
    )
    p_dict.add_argument("-o", "--out", dest="output", help="Output .dict file path.")
    p_dict.add_argument("--overwrite", action="store_true", help="Allow overwriting output.")

    # archive
    p_arc = sub.add_parser("archive", help="Pack a directory into tar and compress it.")
    p_arc.add_argument("folder", help="Directory path to archive.")
    p_arc.add_argument("-o", "--output", help="Output archive path.")
    p_arc.add_argument(
        "--codec",
        choices=("zstd", "gzip", "bz2", "lzma", "xz"),
        default="zstd",
        help="Archive compression codec.",
    )
    p_arc.add_argument("--level", type=int, default=8, help="Compression level.")
    p_arc.add_argument("--verify", action="store_true", help="Verify archive after creation.")
    p_arc.add_argument("--overwrite", action="store_true", help="Allow overwriting output.")

    # extract
    p_ext = sub.add_parser("extract", help="Safely extract a compressed tar archive.")
    p_ext.add_argument("archive", help="Compressed tar archive path.")
    p_ext.add_argument("-o", "--output", required=True, help="Destination directory.")
    p_ext.add_argument("--overwrite", action="store_true", help="Allow overwriting files.")

    # ndjson
    p_nd = sub.add_parser("ndjson", help="Frame-aware NDJSON/JSONL Zstandard compression.")
    p_nd.add_argument("path", help="Source NDJSON/JSONL file.")
    p_nd.add_argument("-o", "--output", help="Output .zst file path.")
    p_nd.add_argument(
        "--lines-per-frame",
        type=int,
        default=1000,
        help="Number of JSON lines per independent zstd frame.",
    )
    p_nd.add_argument("--level", type=int, default=8, help="Zstandard compression level.")
    p_nd.add_argument("--dict", dest="dict_path", help="Path to Zstandard .dict file.")
    p_nd.add_argument("--overwrite", action="store_true", help="Allow overwriting output.")

    # detect
    p_det = sub.add_parser("detect", help="Inspect file profile and recommended strategy.")
    p_det.add_argument("path", help="File path to analyze.")
    p_det.add_argument("--mode", choices=VALID_MODES, default="auto", help="Strategy mode.")

    # codecs
    sub.add_parser("codecs", help="List supported codecs and availability.")

    # inspect-strategy (Phase 21.10 read-only diagnostic)
    p_insp = sub.add_parser(
        "inspect-strategy",
        help="Read-only diagnostic showing strategy selection and ML eligibility.",
    )
    p_insp.add_argument("path", help="Input file path (not modified).")
    p_insp.add_argument("--mode", choices=VALID_MODES, default="balanced", help="Strategy mode.")
    p_insp.add_argument(
        "--strategy",
        choices=("rule-based", "ml-experimental"),
        default="rule-based",
        help="Requested strategy engine.",
    )

    # dataset (Phase 16 intelligence pipeline)
    p_ds = sub.add_parser("dataset", help="Manage public compression benchmark datasets.")
    ds_sub = p_ds.add_subparsers(dest="dataset_cmd", required=True)

    p_ds_list = ds_sub.add_parser("list", help="List registered datasets and live status.")
    p_ds_list.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))

    p_ds_info = ds_sub.add_parser("info", help="Show detailed metadata and license for a dataset.")
    p_ds_info.add_argument("name", help="Registered dataset id (e.g., silesia, canterbury).")
    p_ds_info.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))

    p_ds_dl = ds_sub.add_parser("download", help="Explicitly download one registered dataset.")
    p_ds_dl.add_argument("name", help="Registered dataset id.")
    p_ds_dl.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))
    p_ds_dl.add_argument("--url", help="Optional mirror/override download URL.")
    p_ds_dl.add_argument("--sha256", help="Optional expected archive SHA-256 hex digest.")
    p_ds_dl.add_argument("--force", action="store_true", help="Re-download even if present.")
    p_ds_dl.add_argument("--no-extract", action="store_true", help="Skip archive extraction.")

    p_ds_tr = ds_sub.add_parser(
        "build-training-data",
        help="Combine extracted features and verified benchmarks into training splits.",
    )
    p_ds_tr.add_argument("--dataset", help="Optional single dataset id (default: all available).")
    p_ds_tr.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))

    # benchmark (Phase 16 multi-level codec benchmarking)
    p_bm = sub.add_parser("benchmark", help="Benchmark codecs across downloaded datasets.")
    bm_sub = p_bm.add_subparsers(dest="benchmark_cmd", required=True)

    p_bm_ds = bm_sub.add_parser("dataset", help="Extract features and benchmark one dataset.")
    p_bm_ds.add_argument("name", help="Registered dataset id.")
    p_bm_ds.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))
    p_bm_ds.add_argument("--warmup", type=int, default=1, help="Warm-up runs per (codec, level).")
    p_bm_ds.add_argument("--repeats", type=int, default=2, help="Measured runs per (codec, level).")

    p_bm_all = bm_sub.add_parser("all", help="Benchmark all currently downloaded datasets.")
    p_bm_all.add_argument("--datasets-dir", default=str(DEFAULT_DATASETS_DIR))
    p_bm_all.add_argument("--warmup", type=int, default=1, help="Warm-up runs per (codec, level).")
    p_bm_all.add_argument(
        "--repeats", type=int, default=2, help="Measured runs per (codec, level)."
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the `dfc` CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    t0 = time.perf_counter()

    try:
        if args.cmd == "compress":
            chosen_codec = args.codec
            chosen_level = args.level
            ml_diag: dict | None = None
            if args.strategy == "ml-experimental" and args.codec is None:
                chosen_codec, chosen_level, ml_diag = _resolve_ml_experimental(
                    args.path, mode=args.mode
                )
            man = compress_file(
                args.path,
                args.output,
                mode=args.mode,
                codec=chosen_codec,
                level=chosen_level,
                chunk_size=args.chunk_size,
                threads=args.threads,
                parallel=args.parallel,
                dict_path=args.dict_path,
                overwrite=args.overwrite,
                write_manifest=not args.no_manifest,
            )
            elapsed = time.perf_counter() - t0
            print(
                f"OK {man.output} codec={man.codec} level={man.level} "
                f"ratio={man.compression_ratio:.4f} frames={man.frame_count} "
                f"orig={man.orig_bytes} out={man.out_bytes} time={elapsed:.3f}s"
            )
            if args.ml_diagnostics and ml_diag is not None:
                print(json.dumps(ml_diag, indent=2))
            return 0

        if args.cmd == "decompress":
            out = decompress_file(
                args.path,
                args.output,
                codec=args.codec,
                dict_path=args.dict_path,
                overwrite=args.overwrite,
            )
            print(f"OK decompressed -> {out} ({out.stat().st_size} bytes)")
            return 0

        if args.cmd == "verify":
            verify_manifest(args.manifest, dict_path=args.dict_path)
            print(f"OK verified {args.manifest}")
            return 0

        if args.cmd == "train-dict":
            info = train_dictionary(
                glob_pattern=args.glob,
                root_dir=args.root,
                dict_size=args.size,
                output_path=args.output,
                overwrite=args.overwrite,
            )
            print(
                f"OK dict={info.path} id={info.dict_id} size={info.size_bytes} "
                f"files={info.source_files} samples={info.sample_count} sha256={info.sha256}"
            )
            return 0

        if args.cmd == "archive":
            man = archive_folder(
                args.folder,
                args.output,
                codec=args.codec,
                level=args.level,
                overwrite=args.overwrite,
                write_manifest=True,
            )
            if args.verify:
                verify_manifest(f"{man.output}.dfc.json")
            print(
                f"OK archive={man.output} codec={man.codec} level={man.level} "
                f"ratio={man.compression_ratio:.4f} orig={man.orig_bytes} out={man.out_bytes}"
            )
            return 0

        if args.cmd == "extract":
            files = extract_archive(args.archive, args.output, overwrite=args.overwrite)
            print(f"OK extracted {len(files)} file(s) -> {args.output}")
            return 0

        if args.cmd == "ndjson":
            man = compress_ndjson(
                args.path,
                args.output,
                lines_per_frame=args.lines_per_frame,
                level=args.level,
                dict_path=args.dict_path,
                overwrite=args.overwrite,
            )
            print(
                f"OK ndjson={man.output} frames={man.frame_count} "
                f"ratio={man.compression_ratio:.4f} orig={man.orig_bytes} out={man.out_bytes}"
            )
            return 0

        if args.cmd == "detect":
            plan, profile = choose_strategy(args.path, mode=args.mode)
            print(json.dumps({"profile": profile.to_dict(), "plan": plan.to_dict()}, indent=2))
            return 0

        if args.cmd == "codecs":
            print(json.dumps(available_codecs(), indent=2))
            return 0

        if args.cmd == "inspect-strategy":
            from .intelligence.eligibility import evaluate_ml_eligibility

            elig = evaluate_ml_eligibility(args.path, requested_strategy=args.strategy)
            plan, _ = choose_strategy(args.path, mode=args.mode)
            codec = plan.codec
            level = plan.level
            selected_strategy = "rule-based"
            pred_available = False
            fallback = elig.fallback_required
            if elig.eligible:
                ml_codec, ml_level, diag = _resolve_ml_experimental(args.path, mode=args.mode)
                if ml_codec is not None and ml_level is not None and not diag["used_fallback"]:
                    codec = ml_codec
                    level = ml_level
                    selected_strategy = diag["selected_strategy"]
                    pred_available = True
                    fallback = False
                else:
                    fallback = True
            report = {
                "file_path": args.path,
                "file_size_bytes": elig.file_size_bytes,
                "extension": elig.extension,
                "requested_strategy": args.strategy,
                "selected_strategy": selected_strategy,
                "ml_eligible": elig.eligible,
                "eligibility_reason": elig.reason,
                "model_integrity_ok": elig.model_integrity_ok,
                "schema_ok": elig.schema_ok,
                "selected_codec": codec,
                "selected_level": level,
                "prediction_available": pred_available,
                "used_fallback": fallback,
            }
            print(json.dumps(report, indent=2))
            return 0

        if args.cmd == "dataset":
            return _handle_dataset_cmd(args)

        if args.cmd == "benchmark":
            return _handle_benchmark_cmd(args)

    except (
        DynaCompressError,
        FileNotFoundError,
        NotADirectoryError,
        PermissionError,
        ValueError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 2


def _load_phase21_4_models(model_dir):
    """Delegate to centralized thread-safe Phase 21.4 loader (Phase 21.10)."""
    from .intelligence.eligibility import load_verified_phase21_4_models

    return load_verified_phase21_4_models(model_dir)


def _resolve_ml_experimental(
    file_path: str, mode: str = "balanced"
) -> tuple[str | None, int | None, dict]:
    """Opt-in Phase 21.5 Gradient Boosting optimizer with mandatory rule-based fallback."""
    import math
    from pathlib import Path

    from .intelligence.benchmarker import DEFAULT_CODEC_LEVELS
    from .intelligence.features import extract_file_features
    from .intelligence.ml_predictor import extract_feature_vector
    from .intelligence.optimizer import select_optimal_candidate_guarded

    t_ml0 = time.perf_counter()
    p = Path(file_path)
    codec_order = ("gzip", "bz2", "lzma", "zstd", "brotli")
    codec_to_id = {c: i for i, c in enumerate(codec_order)}
    objective = mode.upper() if mode.upper() in {"FAST", "BALANCED", "MAX"} else "BALANCED"

    diag: dict = {
        "requested_strategy": "ml-experimental",
        "model_version": "phase21_4_gradient_boosting",
        "objective": objective,
        "selected_strategy": "rule-based",
        "used_fallback": True,
        "codec": None,
        "level": None,
        "pred_ratio": None,
        "pred_comp_mbps": None,
        "pred_decomp_mbps": None,
        "pred_memory_mb": None,
        "load_ms": 0.0,
        "rejection_reason": None,
        "overhead_ms": 0.0,
    }
    try:
        from .intelligence.eligibility import (
            evaluate_ml_eligibility,
            resolve_default_model_dir,
            validate_feature_row,
        )

        model_dir = resolve_default_model_dir()
        elig = evaluate_ml_eligibility(p, requested_strategy="ml-experimental", model_dir=model_dir)
        if not elig.eligible:
            diag["rejection_reason"] = elig.reason
            return None, None, diag

        size_b = elig.file_size_bytes
        models, load_ms = _load_phase21_4_models(model_dir)
        diag["load_ms"] = round(load_ms, 2)
        feats = extract_file_features(p, dataset_id="cli_runtime").to_dict()
        base_vec = extract_feature_vector(feats)

        reg_ratio = models["log1p_bytes"]
        reg_comp = models["comp_speed"]
        reg_decomp = models["decomp_speed"]
        reg_mem = models["log1p_memory"]

        candidates: list[dict] = []
        for codec_name, levels in DEFAULT_CODEC_LEVELS.items():
            cid = float(codec_to_id[codec_name])
            for lvl in levels:
                row_vec = base_vec + [cid, float(lvl)]
                if not validate_feature_row(row_vec):
                    diag["rejection_reason"] = (
                        f"Invalid or non-finite feature vector for {codec_name}:{lvl}."
                    )
                    return None, None, diag
                vec = [row_vec]
                log_bytes = float(reg_ratio.predict(vec)[0])
                pred_bytes = math.expm1(max(0.0, min(30.0, log_bytes)))
                pred_ratio = pred_bytes / max(1.0, float(size_b))
                log_mem = float(reg_mem.predict(vec)[0])
                pred_mem_mb = math.expm1(max(0.0, min(30.0, log_mem))) / (1024.0 * 1024.0)
                candidates.append(
                    {
                        "codec": codec_name,
                        "level": int(lvl),
                        "pred_ratio": pred_ratio,
                        "pred_comp_mbps": float(reg_comp.predict(vec)[0]),
                        "pred_decomp_mbps": float(reg_decomp.predict(vec)[0]),
                        "pred_memory_mb": pred_mem_mb,
                    }
                )

        res = select_optimal_candidate_guarded(
            candidates,
            objective=objective,
            file_size_bytes=size_b,
        )
        diag["used_fallback"] = res.used_fallback
        if res.used_fallback or res.selected is None:
            diag["rejection_reason"] = res.reason
            return None, None, diag

        sel = res.selected
        sel_match = next(
            (c for c in candidates if c["codec"] == sel.codec and c["level"] == sel.level),
            None,
        )
        diag["selected_strategy"] = f"ml-gbdt-p21_4:{objective}"
        diag["codec"] = sel.codec
        diag["level"] = sel.level
        diag["pred_ratio"] = sel.pred_ratio
        diag["pred_comp_mbps"] = sel.pred_comp_mbps
        diag["pred_decomp_mbps"] = sel.pred_decomp_mbps
        diag["pred_memory_mb"] = (
            round(float(sel_match["pred_memory_mb"]), 3) if sel_match else None
        )
        return sel.codec, sel.level, diag
    except Exception as exc:
        diag["rejection_reason"] = f"ML regression runtime error: {exc}"
        return None, None, diag
    finally:
        diag["overhead_ms"] = round((time.perf_counter() - t_ml0) * 1000.0, 2)


def _registry_for_dir(datasets_dir: str):
    from pathlib import Path

    return load_registry(Path(datasets_dir) / "metadata" / "registry.json")


def _dataset_input_dir(datasets_dir: str, dataset_id: str):
    from pathlib import Path

    root = Path(datasets_dir) / "raw" / dataset_id
    for subdir in ("unpacked", "files"):
        candidate = root / subdir
        if candidate.is_dir() and any(p.is_file() for p in candidate.rglob("*")):
            return candidate
    return root


def _handle_dataset_cmd(args: argparse.Namespace) -> int:
    from pathlib import Path

    reg = _registry_for_dir(args.datasets_dir)
    root = Path(args.datasets_dir)

    if args.dataset_cmd == "list":
        rows = [
            {
                "id": e.id,
                "name": e.name,
                "estimated_size_mb": e.estimated_size_mb,
                "status": reg.effective_status(e.id, root),
                "commercial_use": e.commercial_use,
            }
            for e in reg.list_datasets()
        ]
        print(json.dumps(rows, indent=2))
        return 0

    if args.dataset_cmd == "info":
        entry = reg.get(args.name)
        data = entry.to_dict()
        data["effective_status"] = reg.effective_status(entry.id, root)
        print(json.dumps(data, indent=2))
        return 0

    if args.dataset_cmd == "download":
        entry = reg.get(args.name)
        meta = download_dataset(
            entry,
            datasets_dir=root,
            url_override=args.url,
            expected_sha256=args.sha256,
            force=args.force,
            extract=not args.no_extract,
        )
        status = "SKIPPED (duplicate)" if meta.skipped_duplicate else "DOWNLOADED"
        print(
            f"OK {status} id={meta.dataset_id} bytes={meta.archive_bytes} "
            f"files={meta.extracted_files} resumed={meta.resumed} sha256={meta.archive_sha256}"
        )
        return 0

    if args.dataset_cmd == "build-training-data":
        dirs = ensure_dataset_dirs(root)
        target_ids = (
            [reg.get(args.dataset).id]
            if args.dataset
            else [e.id for e in reg.list_datasets()]
        )
        feat_rows = []
        bench_rows = []
        failed_count = 0
        for did in target_ids:
            fp = dirs["processed"] / f"{did}_features.csv"
            bp = dirs["benchmarks"] / f"{did}_benchmarks.jsonl"
            fail_p = dirs["benchmarks"] / f"{did}_failures.jsonl"
            if fp.is_file() and bp.is_file():
                feat_rows.extend(load_features_csv(fp))
                bench_rows.extend(load_observations_jsonl(bp))
            if fail_p.is_file():
                failed_count += len(load_observations_jsonl(fail_p))
        records = build_training_records(feat_rows, bench_rows)
        if not records:
            raise FileNotFoundError(
                "No matched feature/benchmark records found. "
                "Download and run `dfc benchmark dataset <name>` first."
            )
        canonical_idx = build_canonical_index(feat_rows)
        idx_path = save_canonical_index(canonical_idx, dirs["metadata"] / "canonical_index.json")
        prefix = args.dataset.lower() if args.dataset else "combined"
        paths = save_training_bundle(
            records,
            dirs["training_data"],
            prefix=prefix,
            failed_runs=failed_count,
            canonical_index=canonical_idx,
        )
        paths["canonical_index"] = idx_path
        print(
            json.dumps(
                {
                    "records": len(records),
                    "unique_canonical_files": canonical_idx["unique_canonical_files"],
                    "duplicate_files": canonical_idx["duplicate_occurrences"],
                    "failed_benchmark_runs": failed_count,
                    "artifacts": {k: str(v) for k, v in paths.items()},
                },
                indent=2,
            )
        )
        return 0

    return 2


def _run_benchmark_for_dataset(
    datasets_dir: str, dataset_id: str, warmup: int, repeats: int
) -> dict:
    from pathlib import Path

    dirs = ensure_dataset_dirs(Path(datasets_dir))
    input_dir = _dataset_input_dir(datasets_dir, dataset_id)
    if not input_dir.is_dir() or not any(p.is_file() for p in input_dir.rglob("*")):
        raise FileNotFoundError(
            f"Dataset '{dataset_id}' is not downloaded in '{input_dir}'. "
            f"Run `dfc dataset download {dataset_id}` first."
        )
    features = extract_directory_features(input_dir, dataset_id=dataset_id)
    feat_path = save_features_csv(features, dirs["processed"] / f"{dataset_id}_features.csv")
    bench_out = dirs["benchmarks"] / f"{dataset_id}_benchmarks.jsonl"
    fail_out = dirs["benchmarks"] / f"{dataset_id}_failures.jsonl"
    observations, failures = benchmark_directory(
        input_dir,
        dataset_id=dataset_id,
        warmup_runs=warmup,
        measured_runs=repeats,
        resume_jsonl=bench_out,
        failures_jsonl=fail_out,
        measure_memory=True,
    )
    bench_path = save_observations_jsonl(observations, bench_out)
    return {
        "dataset_id": dataset_id,
        "files_processed": len(features),
        "verified_observations": len(observations),
        "failed_runs": len(failures),
        "features_csv": str(feat_path),
        "benchmarks_jsonl": str(bench_path),
        "failures_jsonl": str(fail_out),
    }


def _handle_benchmark_cmd(args: argparse.Namespace) -> int:
    from pathlib import Path

    reg = _registry_for_dir(args.datasets_dir)
    root = Path(args.datasets_dir)

    if args.benchmark_cmd == "dataset":
        entry = reg.get(args.name)
        summary = _run_benchmark_for_dataset(
            args.datasets_dir, entry.id, args.warmup, args.repeats
        )
        print(json.dumps(summary, indent=2))
        return 0

    if args.benchmark_cmd == "all":
        downloaded = [
            e.id
            for e in reg.list_datasets()
            if reg.effective_status(e.id, root)
            in {"downloaded", "processed", "benchmarked", "training_ready"}
        ]
        if not downloaded:
            raise FileNotFoundError(
                "No datasets are downloaded locally. "
                "Use `dfc dataset download <name>` to fetch an individual dataset first."
            )
        summaries = [
            _run_benchmark_for_dataset(args.datasets_dir, did, args.warmup, args.repeats)
            for did in downloaded
        ]
        print(json.dumps(summaries, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
