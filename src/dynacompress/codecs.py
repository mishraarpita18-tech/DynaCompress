"""Codec abstraction and implementations for store, gzip, bz2, lzma, zstd, and brotli."""

from __future__ import annotations

import bz2
import gzip
import lzma
import shutil
import zlib
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO

from .exceptions import CodecUnavailableError, CorruptedDataError, UnsupportedCodecError
from .security import DecompressionGuard

try:
    import zstandard as _zstd

    HAS_ZSTANDARD = True
except ImportError:  # pragma: no cover - optional runtime fallback check
    _zstd = None  # type: ignore[assignment]
    HAS_ZSTANDARD = False

try:
    import brotli as _brotli

    HAS_BROTLI = True
except ImportError:  # pragma: no cover - optional runtime fallback check
    _brotli = None  # type: ignore[assignment]
    HAS_BROTLI = False

DEFAULT_IO_CHUNK = 1 << 20  # 1 MiB


class Codec(ABC):
    """Abstract base interface for lossless streaming codecs."""

    name: str
    extension: str
    supports_dictionary: bool = False
    supports_parallel_frames: bool = False

    @property
    def available(self) -> bool:
        """Return True if the codec backend is available in this runtime."""
        return True

    @abstractmethod
    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        """Compress bytes from src into dst and return number of input bytes processed."""

    @abstractmethod
    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        """Decompress bytes from src into dst enforcing guard limits; return output byte count."""

    def compress_bytes(
        self,
        data: bytes,
        *,
        level: int,
        dict_data: bytes | None = None,
    ) -> bytes:
        """Compress an in-memory byte buffer (used for parallel frame compression)."""
        raise NotImplementedError(f"Codec '{self.name}' does not support compress_bytes().")


class StoreCodec(Codec):
    """Lossless pass-through codec (no compression)."""

    name = "store"
    extension = ".store"

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        while chunk := src.read(csize):
            dst.write(chunk)
            total += len(chunk)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        total = 0
        while chunk := src.read(chunk_size):
            guard.check_add(len(chunk))
            dst.write(chunk)
            total += len(chunk)
        return total


class _CountingReader:
    """Thin BinaryIO wrapper that counts raw compressed bytes read from src."""

    def __init__(self, raw: BinaryIO) -> None:
        self._raw = raw
        self.bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        data = self._raw.read(size)
        if data:
            self.bytes_read += len(data)
        return data

    def __getattr__(self, name: str) -> object:
        return getattr(self._raw, name)


class GzipCodec(Codec):
    """Streaming GZIP codec via Python standard library."""

    name = "gzip"
    extension = ".gz"

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        lvl = max(0, min(9, int(level)))
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        with gzip.GzipFile(fileobj=dst, mode="wb", compresslevel=lvl, mtime=0) as gz:
            while chunk := src.read(csize):
                gz.write(chunk)
                total += len(chunk)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        total = 0
        counting_src = _CountingReader(src)
        try:
            with gzip.GzipFile(fileobj=counting_src, mode="rb") as gz:  # type: ignore[arg-type]
                while chunk := gz.read(chunk_size):
                    guard.check_add(len(chunk))
                    dst.write(chunk)
                    total += len(chunk)
            if counting_src.bytes_read == 0:
                raise CorruptedDataError("Empty GZIP stream (0 bytes).")
        except CorruptedDataError:
            raise
        except (zlib.error, OSError, EOFError, ValueError) as exc:
            raise CorruptedDataError(f"GZIP decompression failed: {exc}") from exc
        return total


class Bz2Codec(Codec):
    """Streaming BZIP2 codec via Python standard library."""

    name = "bz2"
    extension = ".bz2"

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        lvl = max(1, min(9, int(level)))
        compressor = bz2.BZ2Compressor(lvl)
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        while chunk := src.read(csize):
            total += len(chunk)
            out = compressor.compress(chunk)
            if out:
                dst.write(out)
        tail = compressor.flush()
        if tail:
            dst.write(tail)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        decompressor = bz2.BZ2Decompressor()
        total = 0
        try:
            while chunk := src.read(chunk_size):
                out = decompressor.decompress(chunk)
                if out:
                    guard.check_add(len(out))
                    dst.write(out)
                    total += len(out)
                # Handle concatenated bz2 streams safely.
                while decompressor.eof and decompressor.unused_data:
                    unused = decompressor.unused_data
                    decompressor = bz2.BZ2Decompressor()
                    out = decompressor.decompress(unused)
                    if out:
                        guard.check_add(len(out))
                        dst.write(out)
                        total += len(out)
            if not decompressor.eof:
                raise CorruptedDataError("Truncated BZIP2 stream (EOF marker missing).")
        except CorruptedDataError:
            raise
        except (OSError, EOFError, ValueError) as exc:
            raise CorruptedDataError(f"BZIP2 decompression failed: {exc}") from exc
        return total


class LzmaCodec(Codec):
    """Streaming LZMA/XZ codec via Python standard library."""

    name = "lzma"
    extension = ".xz"

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        preset = max(0, min(9, int(level)))
        compressor = lzma.LZMACompressor(format=lzma.FORMAT_XZ, preset=preset)
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        while chunk := src.read(csize):
            total += len(chunk)
            out = compressor.compress(chunk)
            if out:
                dst.write(out)
        tail = compressor.flush()
        if tail:
            dst.write(tail)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        decompressor = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
        total = 0
        try:
            while chunk := src.read(chunk_size):
                out = decompressor.decompress(chunk)
                if out:
                    guard.check_add(len(out))
                    dst.write(out)
                    total += len(out)
                while decompressor.eof and decompressor.unused_data:
                    unused = decompressor.unused_data
                    decompressor = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
                    out = decompressor.decompress(unused)
                    if out:
                        guard.check_add(len(out))
                        dst.write(out)
                        total += len(out)
            if not decompressor.eof:
                raise CorruptedDataError("Truncated LZMA/XZ stream (EOF marker missing).")
        except CorruptedDataError:
            raise
        except (lzma.LZMAError, OSError, EOFError, ValueError) as exc:
            raise CorruptedDataError(f"LZMA/XZ decompression failed: {exc}") from exc
        return total


class ZstdCodec(Codec):
    """Streaming Zstandard codec supporting parallel independent frames and dictionaries."""

    name = "zstd"
    extension = ".zst"
    supports_dictionary = True
    supports_parallel_frames = True

    @property
    def available(self) -> bool:
        return HAS_ZSTANDARD

    def _require(self) -> None:
        if not HAS_ZSTANDARD:
            raise CodecUnavailableError(
                "Zstandard backend is not installed. Install with: pip install zstandard"
            )

    def _make_compressor(
        self,
        level: int,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> object:
        self._require()
        lvl = max(1, min(22, int(level)))
        kwargs: dict[str, object] = {"level": lvl, "write_checksum": True}
        if threads > 1 and dict_data is None:
            kwargs["threads"] = threads
        if dict_data is not None:
            kwargs["dict_data"] = _zstd.ZstdCompressionDict(dict_data)
        return _zstd.ZstdCompressor(**kwargs)

    def _make_decompressor(self, dict_data: bytes | None = None) -> object:
        self._require()
        if dict_data is not None:
            return _zstd.ZstdDecompressor(dict_data=_zstd.ZstdCompressionDict(dict_data))
        return _zstd.ZstdDecompressor()

    def compress_bytes(
        self,
        data: bytes,
        *,
        level: int,
        dict_data: bytes | None = None,
    ) -> bytes:
        cctx = self._make_compressor(level=level, threads=1, dict_data=dict_data)
        return cctx.compress(data)  # type: ignore[attr-defined,no-any-return]

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        cctx = self._make_compressor(level=level, threads=threads, dict_data=dict_data)
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        with cctx.stream_writer(dst, closefd=False) as writer:  # type: ignore[attr-defined]
            while chunk := src.read(csize):
                writer.write(chunk)
                total += len(chunk)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        dctx = self._make_decompressor(dict_data=dict_data)
        decompressor = dctx.decompressobj()  # type: ignore[attr-defined]
        total = 0
        total_in = 0
        try:
            while chunk := src.read(chunk_size):
                total_in += len(chunk)
                out = decompressor.decompress(chunk)
                if out:
                    guard.check_add(len(out))
                    dst.write(out)
                    total += len(out)
                # Handle concatenated zstd frames (e.g. parallel frames, NDJSON).
                while decompressor.eof and decompressor.unused_data:
                    unused = decompressor.unused_data
                    decompressor = dctx.decompressobj()  # type: ignore[attr-defined]
                    out = decompressor.decompress(unused)
                    if out:
                        guard.check_add(len(out))
                        dst.write(out)
                        total += len(out)
            if total_in == 0:
                raise CorruptedDataError("Empty Zstandard stream (0 bytes).")
            if not decompressor.eof:
                raise CorruptedDataError("Truncated Zstandard stream (incomplete frame).")
        except CorruptedDataError:
            raise
        except (_zstd.ZstdError, OSError, EOFError, ValueError) as exc:
            raise CorruptedDataError(f"Zstandard decompression failed: {exc}") from exc
        return total


class BrotliCodec(Codec):
    """Streaming Brotli codec via brotli package."""

    name = "brotli"
    extension = ".br"

    @property
    def available(self) -> bool:
        return HAS_BROTLI

    def _require(self) -> None:
        if not HAS_BROTLI:
            raise CodecUnavailableError(
                "Brotli backend is not installed. Install with: pip install brotli"
            )

    def compress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        level: int,
        chunk_size: int = DEFAULT_IO_CHUNK,
        threads: int = 1,
        dict_data: bytes | None = None,
    ) -> int:
        self._require()
        quality = max(0, min(11, int(level)))
        encoder = _brotli.Compressor(quality=quality)
        total = 0
        csize = max(1, chunk_size or DEFAULT_IO_CHUNK)
        while chunk := src.read(csize):
            total += len(chunk)
            out = encoder.process(chunk)
            if out:
                dst.write(out)
        tail = encoder.finish()
        if tail:
            dst.write(tail)
        return total

    def decompress_stream(
        self,
        src: BinaryIO,
        dst: BinaryIO,
        *,
        guard: DecompressionGuard,
        chunk_size: int = DEFAULT_IO_CHUNK,
        dict_data: bytes | None = None,
    ) -> int:
        self._require()
        decoder = _brotli.Decompressor()
        total = 0
        try:
            while chunk := src.read(chunk_size):
                out = decoder.process(chunk)
                if out:
                    guard.check_add(len(out))
                    dst.write(out)
                    total += len(out)
            if not decoder.is_finished():
                raise CorruptedDataError("Truncated Brotli stream (incomplete frame).")
        except CorruptedDataError:
            raise
        except (_brotli.error, OSError, EOFError, ValueError) as exc:
            raise CorruptedDataError(f"Brotli decompression failed: {exc}") from exc
        return total


_REGISTRY: dict[str, Codec] = {
    "store": StoreCodec(),
    "gzip": GzipCodec(),
    "bz2": Bz2Codec(),
    "lzma": LzmaCodec(),
    "xz": LzmaCodec(),
    "zstd": ZstdCodec(),
    "brotli": BrotliCodec(),
}

EXTENSION_TO_CODEC: dict[str, str] = {
    ".store": "store",
    ".gz": "gzip",
    ".bz2": "bz2",
    ".xz": "lzma",
    ".lzma": "lzma",
    ".zst": "zstd",
    ".br": "brotli",
}


def get_codec(name: str) -> Codec:
    """Look up a codec instance by name."""
    key = name.lower()
    if key not in _REGISTRY:
        raise UnsupportedCodecError(
            f"Unknown codec '{name}'. Supported: store, gzip, bz2, lzma, zstd, brotli."
        )
    codec = _REGISTRY[key]
    if not codec.available:
        raise CodecUnavailableError(f"Codec '{codec.name}' is not available in this environment.")
    return codec


def codec_from_path(path: str | Path) -> Codec:
    """Infer codec from compressed file extension."""
    ext = Path(path).suffix.lower()
    if ext not in EXTENSION_TO_CODEC:
        raise UnsupportedCodecError(
            f"Cannot infer codec from extension '{ext}' for '{path}'."
        )
    return get_codec(EXTENSION_TO_CODEC[ext])


def available_codecs() -> dict[str, bool]:
    """Return availability status for each canonical codec."""
    canonical = ("zstd", "gzip", "bz2", "lzma", "brotli", "store")
    return {name: _REGISTRY[name].available for name in canonical}


def copy_file_fallback(src: str | Path, dst: str | Path) -> None:
    """Helper to copy file contents verbatim."""
    with Path(src).open("rb") as fi, Path(dst).open("wb") as fo:
        shutil.copyfileobj(fi, fo, length=DEFAULT_IO_CHUNK)
