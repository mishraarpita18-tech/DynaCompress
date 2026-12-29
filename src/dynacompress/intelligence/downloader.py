"""Safe, explicit dataset download manager with resume, checksum, and zip-slip guards."""

from __future__ import annotations

import json
import shutil
import tarfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from ..exceptions import CorruptedDataError, DynaCompressError, IntegrityError, SecurityError
from ..security import sha256_file, validate_tar_member, write_bytes_atomic
from .registry import DEFAULT_DATASETS_DIR, DatasetEntry, ensure_dataset_dirs

DEFAULT_CHUNK_SIZE = 1 << 18  # 256 KiB
ALLOWED_SCHEMES = frozenset({"https", "http", "file"})


class DownloadError(DynaCompressError):
    """Raised when downloading, resuming, or extracting a dataset fails."""


@dataclass(frozen=True)
class DownloadMetadata:
    """Provenance record saved after downloading and extracting a dataset."""

    dataset_id: str
    dataset_name: str
    source_url: str
    archive_path: str
    archive_sha256: str
    archive_bytes: int
    extracted_dir: str
    extracted_files: int
    resumed: bool
    skipped_duplicate: bool
    downloaded_utc: str
    license: str
    attribution_requirements: str


def _validate_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise SecurityError(f"Unsupported download URL scheme '{parsed.scheme}'.")


def _validate_zip_member(info: zipfile.ZipInfo, dest_dir: Path) -> Path:
    raw_name = info.filename.replace("\\", "/")
    posix = PurePosixPath(raw_name)
    if posix.is_absolute() or (len(raw_name) >= 2 and raw_name[1] == ":"):
        raise SecurityError(f"Absolute path blocked in zip archive: '{info.filename}'.")
    if ".." in posix.parts:
        raise SecurityError(f"Path traversal blocked in zip archive: '{info.filename}'.")
    # Block Unix symlinks encoded in external_attr (S_IFLNK = 0o120000).
    mode = (info.external_attr >> 16) & 0o170000
    if mode == 0o120000:
        raise SecurityError(f"Symlink blocked in zip archive: '{info.filename}'.")

    dest_resolved = dest_dir.resolve()
    target = (dest_resolved / Path(*posix.parts)).resolve()
    try:
        target.relative_to(dest_resolved)
    except ValueError as exc:
        raise SecurityError(f"Zip member escapes destination: '{info.filename}'.") from exc
    return target


def safe_extract_archive(archive_path: Path, dest_dir: Path) -> list[Path]:
    """Validate all archive members before safely extracting tar/zip preserving structure."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = archive_path.name.lower()
    extracted: list[Path] = []

    if name.endswith(".zip"):
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    raise CorruptedDataError(f"Corrupted zip entry detected: '{bad}'.")
                infos = zf.infolist()
                validated = [(info, _validate_zip_member(info, dest_dir)) for info in infos]
                for info, target in validated:
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src_fp, target.open("wb") as dst_fp:
                        shutil.copyfileobj(src_fp, dst_fp, length=DEFAULT_CHUNK_SIZE)
                    extracted.append(target)
        except zipfile.BadZipFile as exc:
            raise CorruptedDataError(f"Invalid zip archive '{archive_path}': {exc}") from exc
        return extracted

    if name.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        try:
            with tarfile.open(archive_path, "r:*") as tar:
                members = tar.getmembers()
                validated = [(m, validate_tar_member(m, dest_dir)) for m in members]
                for member, target in validated:
                    if member.isdir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    if member.isfile():
                        target.parent.mkdir(parents=True, exist_ok=True)
                        src_fp = tar.extractfile(member)
                        if src_fp is None:
                            continue
                        with src_fp, target.open("wb") as dst_fp:
                            shutil.copyfileobj(src_fp, dst_fp, length=DEFAULT_CHUNK_SIZE)
                        extracted.append(target)
        except tarfile.TarError as exc:
            raise CorruptedDataError(f"Invalid tar archive '{archive_path}': {exc}") from exc
        return extracted

    raise DownloadError(f"Unsupported archive format for '{archive_path}'.")


def _download_with_resume(
    url: str,
    dest_file: Path,
    *,
    timeout: float = 60.0,
    max_bytes: int | None = None,
) -> tuple[bool, int]:
    """Download url to dest_file using a `.part` file with HTTP Range resume support.

    Returns (resumed_flag, total_bytes).
    """
    _validate_url(url)
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    part_file = dest_file.with_suffix(dest_file.suffix + ".part")

    existing = part_file.stat().st_size if part_file.is_file() else 0
    headers: dict[str, str] = {"User-Agent": "DynaCompress-DatasetManager/0.1"}
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"

    req = urllib.request.Request(url, headers=headers)  # noqa: S310 - scheme checked above
    resumed = False
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            status = getattr(resp, "status", 200)
            if existing > 0 and status == 206:
                mode = "ab"
                resumed = True
                written = existing
            else:
                mode = "wb"
                written = 0

            with part_file.open(mode) as fp:
                while chunk := resp.read(DEFAULT_CHUNK_SIZE):
                    written += len(chunk)
                    if max_bytes is not None and written > max_bytes:
                        raise DownloadError(
                            f"Download exceeded max_bytes limit ({max_bytes}); aborted safely."
                        )
                    fp.write(chunk)
    except urllib.error.HTTPError as exc:
        if exc.code == 416 and part_file.is_file():
            # Range already satisfied (complete partial file).
            written = part_file.stat().st_size
            resumed = True
        else:
            raise DownloadError(f"HTTP error downloading '{url}': {exc.code} {exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise DownloadError(
            f"Network error downloading '{url}' (partial file kept for resume): {exc}"
        ) from exc

    part_file.replace(dest_file)
    return resumed, written


def _infer_archive_filename(entry: DatasetEntry, url: str) -> str:
    parsed_name = Path(urlparse(url).path).name
    if parsed_name.endswith((".zip", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".tar")):
        return parsed_name
    ext = f".{entry.archive_type}" if entry.archive_type else ".zip"
    return f"{entry.id}{ext}"


def download_dataset(
    entry: DatasetEntry,
    *,
    datasets_dir: str | Path = DEFAULT_DATASETS_DIR,
    url_override: str | None = None,
    expected_sha256: str | None = None,
    force: bool = False,
    extract: bool = True,
    max_bytes: int | None = None,
    timeout: float = 60.0,
) -> DownloadMetadata:
    """Explicitly download a single registered dataset with resume, checksum, and safe extract."""
    url = url_override or entry.download_url
    if not url:
        raise DownloadError(f"Dataset '{entry.id}' has no configured download_url.")

    dirs = ensure_dataset_dirs(datasets_dir)
    raw_root = dirs["raw"] / entry.id
    raw_root.mkdir(parents=True, exist_ok=True)
    archive_name = _infer_archive_filename(entry, url)
    archive_path = raw_root / archive_name
    meta_path = dirs["downloads"] / f"{entry.id}.json"

    sha_target = (expected_sha256 or entry.expected_sha256 or "").lower() or None

    # Duplicate download avoidance when archive + provenance already exist.
    if archive_path.is_file() and meta_path.is_file() and not force:
        actual_sha = sha256_file(archive_path)
        if sha_target is None or actual_sha == sha_target:
            existing_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return DownloadMetadata(
                dataset_id=entry.id,
                dataset_name=entry.name,
                source_url=url,
                archive_path=str(archive_path),
                archive_sha256=actual_sha,
                archive_bytes=archive_path.stat().st_size,
                extracted_dir=str(raw_root / "files"),
                extracted_files=int(existing_meta.get("extracted_files", 0)),
                resumed=False,
                skipped_duplicate=True,
                downloaded_utc=str(existing_meta.get("downloaded_utc", "")),
                license=entry.license,
                attribution_requirements=entry.attribution_requirements,
            )

    resumed, size_bytes = _download_with_resume(
        url,
        archive_path,
        timeout=timeout,
        max_bytes=max_bytes,
    )

    actual_sha = sha256_file(archive_path)
    if sha_target is not None and actual_sha != sha_target:
        archive_path.unlink(missing_ok=True)
        raise IntegrityError(
            f"Checksum mismatch for dataset '{entry.id}': "
            f"expected {sha_target[:12]}..., got {actual_sha[:12]}..."
        )

    extracted_dir = raw_root / "files"
    extracted_files: list[Path] = []
    if extract:
        extracted_files = safe_extract_archive(archive_path, extracted_dir)

    meta = DownloadMetadata(
        dataset_id=entry.id,
        dataset_name=entry.name,
        source_url=url,
        archive_path=str(archive_path),
        archive_sha256=actual_sha,
        archive_bytes=size_bytes,
        extracted_dir=str(extracted_dir),
        extracted_files=len(extracted_files),
        resumed=resumed,
        skipped_duplicate=False,
        downloaded_utc=datetime.now(timezone.utc).isoformat(),
        license=entry.license,
        attribution_requirements=entry.attribution_requirements,
    )
    write_bytes_atomic(
        meta_path,
        (json.dumps(asdict(meta), indent=2) + "\n").encode("utf-8"),
        overwrite=True,
    )
    return meta
