"""Security and reliability helpers: atomic writes, overwrite checks, safe tar extraction."""

from __future__ import annotations

import hashlib
import os
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from .exceptions import OverwriteError, ResourceLimitError, SecurityError

DEFAULT_MAX_OUTPUT_BYTES = 10 * 1024 * 1024 * 1024  # 10 GiB
DEFAULT_MAX_RATIO = 500.0
DEFAULT_HASH_CHUNK = 1 << 20  # 1 MiB


def sha256_file(path: str | Path, chunk_size: int = DEFAULT_HASH_CHUNK) -> str:
    """Compute hex SHA-256 digest of a file using streaming reads."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as fp:
        while chunk := fp.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def ensure_output_allowed(dst: str | Path, overwrite: bool = False) -> Path:
    """Ensure destination path does not overwrite an existing file unless allowed."""
    target = Path(dst)
    if target.exists() and not overwrite:
        raise OverwriteError(
            f"Refusing to overwrite existing file '{target}'. Pass overwrite=True / --overwrite."
        )
    return target


@contextmanager
def atomic_write_bytes(dst: str | Path, overwrite: bool = False) -> Iterator[BinaryIO]:
    """Open a same-directory temporary file and atomically replace destination on success.

    Guarantees temp-file cleanup if any exception occurs.
    """
    target = ensure_output_allowed(dst, overwrite=overwrite)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".dfc.tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fp:
            yield fp
            fp.flush()
            os.fsync(fp.fileno())
        if target.exists() and not overwrite:
            raise OverwriteError(f"Destination '{target}' appeared during write.")
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def write_bytes_atomic(dst: str | Path, data: bytes, overwrite: bool = False) -> Path:
    """Atomically write raw bytes to dst."""
    target = Path(dst)
    with atomic_write_bytes(target, overwrite=overwrite) as fp:
        fp.write(data)
    return target


class DecompressionGuard:
    """Enforces maximum output size and expansion ratio during streaming decompression."""

    def __init__(
        self,
        input_bytes: int,
        max_output_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
        max_ratio: float = DEFAULT_MAX_RATIO,
        min_bytes_for_ratio: int = 1024 * 1024,
    ) -> None:
        self.input_bytes = max(1, input_bytes)
        self.max_output_bytes = max_output_bytes
        self.max_ratio = max_ratio
        self.min_bytes_for_ratio = min_bytes_for_ratio
        self.written = 0

    def check_add(self, nbytes: int) -> None:
        """Validate adding nbytes to output; raise ResourceLimitError if limit exceeded."""
        self.written += nbytes
        if self.written > self.max_output_bytes:
            raise ResourceLimitError(
                f"Decompressed output exceeds max_output_bytes limit ({self.max_output_bytes})."
            )
        if self.written >= self.min_bytes_for_ratio:
            ratio = self.written / self.input_bytes
            if ratio > self.max_ratio:
                raise ResourceLimitError(
                    f"Decompression ratio {ratio:.1f}x exceeds limit {self.max_ratio:.1f}x."
                )


def validate_tar_member(
    member: tarfile.TarInfo,
    dest_dir: Path,
    *,
    allow_symlinks: bool = False,
) -> Path:
    """Validate a tar archive member path against zip-slip and unsafe entry types."""
    if member.isdev() or member.ischr() or member.isblk() or member.isfifo():
        raise SecurityError(f"Unsafe archive device/FIFO entry blocked: '{member.name}'.")
    if (member.issym() or member.islnk()) and not allow_symlinks:
        raise SecurityError(f"Archive link entry blocked for safety: '{member.name}'.")

    raw_name = member.name.replace("\\", "/")
    posix = PurePosixPath(raw_name)
    if posix.is_absolute() or (len(raw_name) >= 2 and raw_name[1] == ":"):
        raise SecurityError(f"Absolute path blocked in archive: '{member.name}'.")
    if ".." in posix.parts:
        raise SecurityError(f"Path traversal blocked in archive: '{member.name}'.")

    dest_resolved = dest_dir.resolve()
    target_path = (dest_resolved / Path(*posix.parts)).resolve()
    try:
        target_path.relative_to(dest_resolved)
    except ValueError as exc:
        raise SecurityError(
            f"Archive member escapes extraction directory: '{member.name}'."
        ) from exc

    return target_path
