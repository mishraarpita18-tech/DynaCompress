"""DynaCompress — smart content-aware lossless file compression utility."""

from .codecs import available_codecs, codec_from_path, get_codec
from .detector import FileProfile, analyze_file, compute_entropy, detect_magic_bytes
from .dictionary import DictionaryInfo, DictionaryManager, train_dictionary
from .engine import (
    archive_folder,
    compress_file,
    compress_ndjson,
    decompress_file,
    extract_archive,
    verify_manifest,
)
from .manifest import Manifest, load_manifest, manifest_path_for, save_manifest
from .strategy import CompressionPlan, choose_strategy

__version__ = "0.1.0"

__all__ = [
    "CompressionPlan",
    "DictionaryInfo",
    "DictionaryManager",
    "FileProfile",
    "Manifest",
    "__version__",
    "analyze_file",
    "archive_folder",
    "available_codecs",
    "choose_strategy",
    "codec_from_path",
    "compress_file",
    "compress_ndjson",
    "compute_entropy",
    "decompress_file",
    "detect_magic_bytes",
    "extract_archive",
    "get_codec",
    "load_manifest",
    "manifest_path_for",
    "save_manifest",
    "train_dictionary",
    "verify_manifest",
]
