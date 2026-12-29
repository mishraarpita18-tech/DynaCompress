"""Dataset registry loader, validator, and provenance status tracker."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..exceptions import DynaCompressError
from ..security import write_bytes_atomic

DEFAULT_DATASETS_DIR = Path("datasets")
DEFAULT_REGISTRY_PATH = DEFAULT_DATASETS_DIR / "metadata" / "registry.json"
VALID_STATUSES = frozenset(
    {"registered", "downloaded", "processed", "benchmarked", "training_ready"}
)
REQUIRED_DATASET_FIELDS = (
    "id",
    "name",
    "official_source",
    "description",
    "file_categories",
    "license",
    "attribution_requirements",
    "download_instructions",
    "status",
)


class RegistryError(DynaCompressError):
    """Raised when the dataset registry is missing, malformed, or invalid."""


@dataclass(frozen=True)
class DatasetEntry:
    """Validated metadata entry for a single registered public compression corpus."""

    id: str
    name: str
    official_source: str
    description: str
    file_categories: list[str]
    license: str
    attribution_requirements: str
    download_instructions: str
    status: str = "registered"
    download_url: str | None = None
    archive_type: str | None = None
    estimated_size_mb: float | None = None
    size_notes: str = ""
    commercial_use: str = "verify_required"
    redistribution_allowed: str = "verify_required"
    expected_sha256: str | None = None
    checksum_notes: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize entry to a JSON-compatible dictionary."""
        data = asdict(self)
        extra = data.pop("extra", {})
        data.update(extra)
        return data


def _validate_entry(raw: Any) -> DatasetEntry:
    if not isinstance(raw, dict):
        raise RegistryError("Each dataset registry entry must be a JSON object.")
    missing = [f for f in REQUIRED_DATASET_FIELDS if f not in raw or raw[f] in (None, "")]
    if missing:
        raise RegistryError(f"Dataset entry missing required fields: {', '.join(missing)}.")

    status = str(raw["status"])
    if status not in VALID_STATUSES:
        raise RegistryError(
            f"Invalid status '{status}' for dataset '{raw['id']}'. "
            f"Expected one of: {', '.join(sorted(VALID_STATUSES))}."
        )
    if not isinstance(raw["file_categories"], list) or not raw["file_categories"]:
        raise RegistryError(f"Dataset '{raw['id']}' must define non-empty file_categories list.")

    sha = raw.get("expected_sha256")
    if sha is not None and (not isinstance(sha, str) or len(sha) != 64):
        raise RegistryError(f"Dataset '{raw['id']}' has invalid expected_sha256 digest.")

    known_keys = {
        "id",
        "name",
        "official_source",
        "description",
        "file_categories",
        "license",
        "attribution_requirements",
        "download_instructions",
        "status",
        "download_url",
        "archive_type",
        "estimated_size_mb",
        "size_notes",
        "commercial_use",
        "redistribution_allowed",
        "expected_sha256",
        "checksum_notes",
    }
    extra = {k: v for k, v in raw.items() if k not in known_keys}

    return DatasetEntry(
        id=str(raw["id"]).strip().lower(),
        name=str(raw["name"]),
        official_source=str(raw["official_source"]),
        description=str(raw["description"]),
        file_categories=[str(c) for c in raw["file_categories"]],
        license=str(raw["license"]),
        attribution_requirements=str(raw["attribution_requirements"]),
        download_instructions=str(raw["download_instructions"]),
        status=status,
        download_url=raw.get("download_url"),
        archive_type=raw.get("archive_type"),
        estimated_size_mb=(
            float(raw["estimated_size_mb"]) if raw.get("estimated_size_mb") is not None else None
        ),
        size_notes=str(raw.get("size_notes", "")),
        commercial_use=str(raw.get("commercial_use", "verify_required")),
        redistribution_allowed=str(raw.get("redistribution_allowed", "verify_required")),
        expected_sha256=sha.lower() if sha else None,
        checksum_notes=str(raw.get("checksum_notes", "")),
        extra=extra,
    )


class DatasetRegistry:
    """In-memory view over datasets/metadata/registry.json."""

    def __init__(self, entries: list[DatasetEntry], path: Path) -> None:
        self.path = path
        self._entries: dict[str, DatasetEntry] = {}
        for entry in entries:
            if entry.id in self._entries:
                raise RegistryError(f"Duplicate dataset id '{entry.id}' in registry.")
            self._entries[entry.id] = entry

    def list_datasets(self) -> list[DatasetEntry]:
        """Return all registered dataset entries sorted by id."""
        return [self._entries[k] for k in sorted(self._entries)]

    def get(self, dataset_id: str) -> DatasetEntry:
        """Look up a registered dataset by id (case-insensitive)."""
        key = dataset_id.strip().lower()
        if key not in self._entries:
            available = ", ".join(sorted(self._entries))
            raise RegistryError(f"Unknown dataset '{dataset_id}'. Registered: {available}.")
        return self._entries[key]

    def effective_status(self, dataset_id: str, datasets_dir: Path | None = None) -> str:
        """Compute live dataset status from local workspace artifacts without mutating registry."""
        entry = self.get(dataset_id)
        root = datasets_dir or self.path.parent.parent
        training_file = root / "training_data" / f"{entry.id}_training.jsonl"
        if training_file.is_file() and training_file.stat().st_size > 0:
            return "training_ready"
        bench_file = root / "metadata" / "benchmarks" / f"{entry.id}_benchmarks.jsonl"
        if bench_file.is_file() and bench_file.stat().st_size > 0:
            return "benchmarked"
        feat_file = root / "processed" / f"{entry.id}_features.csv"
        if feat_file.is_file() and feat_file.stat().st_size > 0:
            return "processed"
        raw_dir = root / "raw" / entry.id
        if raw_dir.is_dir() and any(p.is_file() for p in raw_dir.rglob("*")):
            return "downloaded"
        return entry.status

    def save(self) -> Path:
        """Atomically persist registry JSON."""
        payload = {
            "schema_version": "1.0",
            "datasets": [entry.to_dict() for entry in self.list_datasets()],
        }
        raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
        return write_bytes_atomic(self.path, raw, overwrite=True)


def load_registry(registry_path: str | Path = DEFAULT_REGISTRY_PATH) -> DatasetRegistry:
    """Load and validate a dataset registry JSON file."""
    path = Path(registry_path)
    if not path.is_file():
        raise RegistryError(f"Dataset registry not found at '{path}'.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"Failed to read registry JSON '{path}': {exc}") from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("datasets"), list):
        raise RegistryError(f"Registry '{path}' must be an object with a 'datasets' list.")

    entries = [_validate_entry(item) for item in raw["datasets"]]
    return DatasetRegistry(entries, path)


def ensure_dataset_dirs(base_dir: str | Path = DEFAULT_DATASETS_DIR) -> dict[str, Path]:
    """Create standard dataset directory layout if absent."""
    root = Path(base_dir)
    paths = {
        "root": root,
        "raw": root / "raw",
        "processed": root / "processed",
        "metadata": root / "metadata",
        "downloads": root / "metadata" / "downloads",
        "benchmarks": root / "metadata" / "benchmarks",
        "training_data": root / "training_data",
    }
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths
