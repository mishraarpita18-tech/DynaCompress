"""Exception hierarchy for DynaCompress."""

from __future__ import annotations


class DynaCompressError(Exception):
    """Base exception for all DynaCompress errors."""


class CodecUnavailableError(DynaCompressError):
    """Raised when a requested compression codec or backend is not installed."""


class UnsupportedCodecError(DynaCompressError):
    """Raised when an unknown codec name or file extension is encountered."""


class CorruptedDataError(DynaCompressError):
    """Raised when compressed data, headers, or streams cannot be decoded."""


class IntegrityError(DynaCompressError):
    """Raised when SHA-256 verification fails."""


class ManifestError(DynaCompressError):
    """Raised when a .dfc.json manifest is missing, malformed, or invalid."""


class DictionaryError(DynaCompressError):
    """Raised when dictionary training, loading, or validation fails."""


class SecurityError(DynaCompressError):
    """Raised when a security check fails (path traversal, symlink, etc.)."""


class ResourceLimitError(SecurityError):
    """Raised when decompression exceeds configured byte or ratio limits."""


class OverwriteError(DynaCompressError):
    """Raised when an output path already exists and overwrite is disabled."""
