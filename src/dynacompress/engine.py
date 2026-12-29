"""Core compression, parallel frame, decompression, archive, NDJSON, and verification engine."""

from __future__ import annotations

import hashlib
import os
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import BinaryIO

from .codecs import (
    DEFAULT_IO_CHUNK,
    ZstdCodec,
    codec_from_path,
    get_codec,
)
from .dictionary import DictionaryManager
from .exceptions import (
    CorruptedDataError,
    IntegrityError,
    SecurityError,
    UnsupportedCodecError,
)
from .manifest import Manifest, load_manifest, manifest_path_for, save_manifest
from .security import (
    DEFAULT_MAX_OUTPUT_BYTES,
    DEFAULT_MAX_RATIO,
    DecompressionGuard,
    atomic_write_bytes,
    ensure_output_allowed,
    sha256_file,
    validate_tar_member,
)
from .strategy import CompressionPlan, choose_strategy


class _HashingReader:
    """Single-pass SHA-256 reader wrapper so streaming compression hashes while reading."""

    def __init__(self, raw: BinaryIO) -> None:
        self._raw = raw
        self._digest = hashlib.sha256()

    def read(self, size: int = -1) -> bytes:
        data = self._raw.read(size)
        if data:
            self._digest.update(data)
        return data

    def hexdigest(self) -> str:
        return self._digest.hexdigest()

    def __getattr__(self, name: str) -> object:
        return getattr(self._raw, name)


def _compress_zstd_parallel_frames(
    src_path: Path,
    dst_path: Path,
    plan: CompressionPlan,
    *,
    dict_data: bytes | None,
    overwrite: bool,
) -> tuple[int, int, str]:
    """Compress src into concatenated independent zstd frames using a thread pool.

    Returns (input_bytes_processed, frame_count, sha256_hexdigest).
    """
    codec = get_codec("zstd")
    assert isinstance(codec, ZstdCodec)
    workers = max(1, min(plan.threads, os.cpu_count() or 1))
    chunk_size = max(64 * 1024, plan.chunk_size)

    total_in = 0
    frame_count = 0
    digest = hashlib.sha256()

    with (
        src_path.open("rb") as fi,
        atomic_write_bytes(dst_path, overwrite=overwrite) as fo,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        batch: list[bytes] = []
        while True:
            chunk = fi.read(chunk_size)
            if chunk:
                total_in += len(chunk)
                digest.update(chunk)
                batch.append(chunk)
            if batch and (len(batch) >= workers * 2 or not chunk):
                futures = [
                    pool.submit(
                        codec.compress_bytes,
                        data,
                        level=plan.level,
                        dict_data=dict_data,
                    )
                    for data in batch
                ]
                for fut in futures:
                    fo.write(fut.result())
                    frame_count += 1
                batch.clear()
            if not chunk:
                break

    return total_in, max(1, frame_count), digest.hexdigest()


def compress_file(
    src: str | Path,
    dst: str | Path | None = None,
    *,
    mode: str = "auto",
    codec: str | None = None,
    level: int | None = None,
    chunk_size: int | None = None,
    threads: int = 1,
    parallel: bool = False,
    dict_path: str | Path | None = None,
    overwrite: bool = False,
    write_manifest: bool = True,
) -> Manifest:
    """Compress a single file using content-aware strategy selection and atomic writes."""
    src_path = Path(src)
    if not src_path.is_file():
        raise FileNotFoundError(f"Source file not found: '{src_path}'.")

    dict_bytes: bytes | None = None
    dict_id: str | None = None
    dict_sha: str | None = None
    if dict_path is not None:
        dict_bytes, dict_id, dict_sha = DictionaryManager().load(dict_path)

    plan, _profile = choose_strategy(
        src_path,
        mode=mode,
        codec_override=codec,
        level_override=level,
        chunk_size=chunk_size,
        threads=threads,
        dict_id=dict_id,
    )
    selected_codec = get_codec(plan.codec)

    # Ignore dictionary if strategy picked a non-zstd codec without explicit override.
    active_dict = dict_bytes if selected_codec.supports_dictionary else None
    active_dict_id = dict_id if active_dict is not None else None
    active_dict_sha = dict_sha if active_dict is not None else None

    dst_path = Path(dst) if dst is not None else Path(f"{src_path}{selected_codec.extension}")
    ensure_output_allowed(dst_path, overwrite=overwrite)

    use_parallel = (
        parallel
        and selected_codec.supports_parallel_frames
        and not plan.store
        and threads > 1
        and src_path.stat().st_size > max(64 * 1024, plan.chunk_size)
    )

    if use_parallel:
        orig_bytes, frame_count, orig_sha = _compress_zstd_parallel_frames(
            src_path,
            dst_path,
            plan,
            dict_data=active_dict,
            overwrite=overwrite,
        )
    else:
        with src_path.open("rb") as fi, atomic_write_bytes(dst_path, overwrite=overwrite) as fo:
            h_reader = _HashingReader(fi)
            orig_bytes = selected_codec.compress_stream(
                h_reader,
                fo,
                level=plan.level,
                chunk_size=plan.chunk_size or DEFAULT_IO_CHUNK,
                threads=plan.threads,
                dict_data=active_dict,
            )
            orig_sha = h_reader.hexdigest()
        frame_count = 1

    out_bytes = dst_path.stat().st_size
    manifest = Manifest(
        source=str(src_path),
        output=str(dst_path),
        codec=selected_codec.name,
        level=plan.level,
        chunk=plan.chunk_size,
        sha256=orig_sha,
        orig_bytes=orig_bytes,
        out_bytes=out_bytes,
        dict_id=active_dict_id,
        dict_sha256=active_dict_sha,
        mode=mode,
        parallel=use_parallel,
        frame_count=frame_count,
        reason=plan.reason,
    )
    if write_manifest:
        save_manifest(manifest, overwrite=overwrite)
    return manifest


def _default_decompressed_path(src_path: Path, codec_ext: str) -> Path:
    name = src_path.name
    if name.lower().endswith(codec_ext.lower()):
        stripped = name[: -len(codec_ext)]
        return src_path.with_name(stripped or f"{name}.out")
    return src_path.with_name(f"{name}.out")


def decompress_file(
    src: str | Path,
    dst: str | Path | None = None,
    *,
    codec: str | None = None,
    dict_path: str | Path | None = None,
    expected_dict_sha256: str | None = None,
    overwrite: bool = False,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    max_ratio: float = DEFAULT_MAX_RATIO,
) -> Path:
    """Safely decompress a compressed file to dst with atomic write and resource limits."""
    src_path = Path(src)
    if not src_path.is_file():
        raise FileNotFoundError(f"Compressed file not found: '{src_path}'.")

    selected_codec = get_codec(codec) if codec is not None else codec_from_path(src_path)
    dst_path = Path(dst) if dst is not None else _default_decompressed_path(
        src_path, selected_codec.extension
    )
    ensure_output_allowed(dst_path, overwrite=overwrite)

    dict_bytes: bytes | None = None
    if dict_path is not None:
        dict_bytes, _did, _dsha = DictionaryManager().load(
            dict_path,
            expected_sha256=expected_dict_sha256,
        )

    guard = DecompressionGuard(
        input_bytes=src_path.stat().st_size,
        max_output_bytes=max_output_bytes,
        max_ratio=max_ratio,
    )
    with src_path.open("rb") as fi, atomic_write_bytes(dst_path, overwrite=overwrite) as fo:
        selected_codec.decompress_stream(
            fi,
            fo,
            guard=guard,
            chunk_size=DEFAULT_IO_CHUNK,
            dict_data=dict_bytes,
        )
    return dst_path


class _HashingSink:
    """In-memory BinaryIO sink that hashes and counts decompressed bytes without temp files."""

    def __init__(self) -> None:
        self._digest = hashlib.sha256()
        self.bytes_written = 0

    def write(self, data: bytes) -> int:
        mv = memoryview(data)
        self._digest.update(mv)
        n = len(mv)
        self.bytes_written += n
        return n

    def flush(self) -> None:
        pass

    def hexdigest(self) -> str:
        return self._digest.hexdigest()


def verify_manifest(
    manifest_file: str | Path,
    *,
    dict_path: str | Path | None = None,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    max_ratio: float = DEFAULT_MAX_RATIO,
) -> bool:
    """Round-trip decompress manifest.output in streaming memory and verify SHA-256 & byte size."""
    man = load_manifest(manifest_file)
    artifact = Path(man.output)
    if not artifact.is_file():
        raise FileNotFoundError(f"Compressed artifact not found: '{artifact}'.")

    if artifact.stat().st_size != man.out_bytes:
        raise IntegrityError(
            f"Compressed artifact size mismatch: expected {man.out_bytes} bytes, "
            f"found {artifact.stat().st_size} bytes."
        )

    if man.dict_sha256 and dict_path is None:
        raise IntegrityError(
            f"Artifact requires dictionary '{man.dict_id}' "
            f"(sha256={man.dict_sha256[:12]}...) to verify."
        )

    dict_bytes: bytes | None = None
    if dict_path is not None:
        dict_bytes, _did, _dsha = DictionaryManager().load(
            dict_path,
            expected_sha256=man.dict_sha256,
        )

    selected_codec = get_codec(man.codec)
    guard = DecompressionGuard(
        input_bytes=artifact.stat().st_size,
        max_output_bytes=max_output_bytes,
        max_ratio=max_ratio,
    )
    sink = _HashingSink()
    with artifact.open("rb") as fi:
        selected_codec.decompress_stream(
            fi,
            sink,  # type: ignore[arg-type]
            guard=guard,
            chunk_size=DEFAULT_IO_CHUNK,
            dict_data=dict_bytes,
        )

    if sink.bytes_written != man.orig_bytes:
        raise IntegrityError(
            f"Decompressed size mismatch: expected {man.orig_bytes} bytes, "
            f"got {sink.bytes_written}."
        )
    actual_sha = sink.hexdigest()
    if actual_sha != man.sha256:
        raise IntegrityError(
            f"SHA-256 mismatch: expected {man.sha256}, got {actual_sha}."
        )
    return True


def archive_folder(
    folder: str | Path,
    dst: str | Path | None = None,
    *,
    codec: str = "zstd",
    level: int = 8,
    overwrite: bool = False,
    write_manifest: bool = True,
) -> Manifest:
    """Pack a directory into a tar stream and compress with zstd/gzip/xz."""
    src_dir = Path(folder)
    if not src_dir.is_dir():
        raise NotADirectoryError(f"Folder not found: '{src_dir}'.")

    codec_name = codec.lower()
    if codec_name not in {"zstd", "gzip", "xz", "lzma", "bz2"}:
        raise UnsupportedCodecError(
            f"Archive mode supports zstd, gzip, bz2, lzma/xz; got '{codec}'."
        )
    selected = get_codec(codec_name)
    dst_path = (
        Path(dst)
        if dst is not None
        else Path(f"{src_dir.name}.tar{selected.extension}")
    )
    ensure_output_allowed(dst_path, overwrite=overwrite)

    with tempfile.NamedTemporaryFile(prefix=".dfc_tar_", suffix=".tar", delete=False) as tmp_tar:
        tar_path = Path(tmp_tar.name)
    try:
        with tarfile.open(tar_path, mode="w") as tar:
            tar.add(src_dir, arcname=src_dir.name)
        tar_sha = sha256_file(tar_path)
        with tar_path.open("rb") as fi, atomic_write_bytes(dst_path, overwrite=overwrite) as fo:
            orig_bytes = selected.compress_stream(fi, fo, level=level, chunk_size=DEFAULT_IO_CHUNK)
    finally:
        tar_path.unlink(missing_ok=True)

    manifest = Manifest(
        source=str(src_dir),
        output=str(dst_path),
        codec=selected.name,
        level=level,
        chunk=DEFAULT_IO_CHUNK,
        sha256=tar_sha,
        orig_bytes=orig_bytes,
        out_bytes=dst_path.stat().st_size,
        mode="archive",
        reason=f"Tar archive compressed with {selected.name} level {level}.",
    )
    if write_manifest:
        save_manifest(manifest, path=manifest_path_for(dst_path), overwrite=overwrite)
    return manifest


def extract_archive(
    archive_path: str | Path,
    dest_dir: str | Path,
    *,
    allow_symlinks: bool = False,
    overwrite: bool = False,
    max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    max_ratio: float = DEFAULT_MAX_RATIO,
) -> list[Path]:
    """Safely decompress and extract a compressed tar archive blocking path traversal."""
    src_path = Path(archive_path)
    out_dir = Path(dest_dir)
    if not src_path.is_file():
        raise FileNotFoundError(f"Archive not found: '{src_path}'.")
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(prefix=".dfc_untar_", suffix=".tar", delete=False) as tmp_tar:
        tar_path = Path(tmp_tar.name)

    extracted: list[Path] = []
    try:
        decompress_file(
            src_path,
            tar_path,
            overwrite=True,
            max_output_bytes=max_output_bytes,
            max_ratio=max_ratio,
        )
        try:
            with tarfile.open(tar_path, mode="r:") as tar:
                members = tar.getmembers()
                # Validate ALL members before extracting anything (fail closed).
                validated = [
                    (m, validate_tar_member(m, out_dir, allow_symlinks=allow_symlinks))
                    for m in members
                ]
                for member, target_path in validated:
                    if member.isdir():
                        target_path.mkdir(parents=True, exist_ok=True)
                        continue
                    if member.isfile():
                        if target_path.exists() and not overwrite:
                            raise SecurityError(
                                f"Refusing to overwrite existing extracted file '{target_path}'."
                            )
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        src_fp = tar.extractfile(member)
                        if src_fp is None:
                            continue
                        with src_fp, atomic_write_bytes(target_path, overwrite=overwrite) as dst_fp:
                            while chunk := src_fp.read(DEFAULT_IO_CHUNK):
                                dst_fp.write(chunk)
                        extracted.append(target_path)
        except tarfile.TarError as exc:
            raise CorruptedDataError(f"Invalid tar archive: {exc}") from exc
    finally:
        tar_path.unlink(missing_ok=True)
    return extracted


def compress_ndjson(
    src: str | Path,
    dst: str | Path | None = None,
    *,
    lines_per_frame: int = 1000,
    level: int = 8,
    dict_path: str | Path | None = None,
    overwrite: bool = False,
    write_manifest: bool = True,
) -> Manifest:
    """Compress an NDJSON/JSONL file into independent line-aligned Zstandard frames."""
    src_path = Path(src)
    if not src_path.is_file():
        raise FileNotFoundError(f"NDJSON source file not found: '{src_path}'.")
    if lines_per_frame < 1:
        raise ValueError("lines_per_frame must be >= 1.")

    codec = get_codec("zstd")
    assert isinstance(codec, ZstdCodec)

    dict_bytes: bytes | None = None
    dict_id: str | None = None
    dict_sha: str | None = None
    if dict_path is not None:
        dict_bytes, dict_id, dict_sha = DictionaryManager().load(dict_path)

    dst_path = Path(dst) if dst is not None else Path(f"{src_path}.zst")
    ensure_output_allowed(dst_path, overwrite=overwrite)
    orig_sha = sha256_file(src_path)

    orig_bytes = 0
    frame_count = 0
    buf: list[bytes] = []

    with src_path.open("rb") as fi, atomic_write_bytes(dst_path, overwrite=overwrite) as fo:
        for line in fi:
            buf.append(line)
            orig_bytes += len(line)
            if len(buf) >= lines_per_frame:
                fo.write(codec.compress_bytes(b"".join(buf), level=level, dict_data=dict_bytes))
                frame_count += 1
                buf.clear()
        if buf or frame_count == 0:
            fo.write(codec.compress_bytes(b"".join(buf), level=level, dict_data=dict_bytes))
            frame_count += 1

    manifest = Manifest(
        source=str(src_path),
        output=str(dst_path),
        codec="zstd",
        level=level,
        chunk=lines_per_frame,
        sha256=orig_sha,
        orig_bytes=orig_bytes,
        out_bytes=dst_path.stat().st_size,
        dict_id=dict_id,
        dict_sha256=dict_sha,
        mode="ndjson",
        parallel=False,
        frame_count=frame_count,
        reason=f"Frame-aware NDJSON zstd compression ({lines_per_frame} lines/frame).",
    )
    if write_manifest:
        save_manifest(manifest, overwrite=overwrite)
    return manifest
