"""Tests for dataset registry loading, validation, and live status calculation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dynacompress.intelligence.registry import RegistryError, load_registry


def test_default_registry_contains_five_datasets() -> None:
    reg_path = Path(__file__).resolve().parents[1] / "datasets" / "metadata" / "registry.json"
    reg = load_registry(reg_path)
    ids = [e.id for e in reg.list_datasets()]
    assert ids == ["calgary", "canterbury", "loghub", "silesia", "zlib_ng_corpora"]

    silesia = reg.get("silesia")
    assert silesia.official_source == "https://github.com/MiloszKrajewski/SilesiaCorpus"
    assert silesia.status == "registered"

    loghub = reg.get("loghub")
    assert "research" in loghub.license.lower()
    assert "2023" in loghub.attribution_requirements


def test_registry_validation_errors(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"datasets": [{"id": "x"}]}), encoding="utf-8")
    with pytest.raises(RegistryError, match="missing required"):
        load_registry(bad)

    dup = tmp_path / "dup.json"
    entry = {
        "id": "same",
        "name": "Same",
        "official_source": "https://example.com",
        "description": "d",
        "file_categories": ["text"],
        "license": "mit",
        "attribution_requirements": "attr",
        "download_instructions": "dl",
        "status": "registered",
    }
    dup.write_text(json.dumps({"datasets": [entry, entry]}), encoding="utf-8")
    with pytest.raises(RegistryError, match="Duplicate dataset id"):
        load_registry(dup)


def test_effective_status_progression(tmp_path: Path) -> None:
    entry = {
        "id": "mini",
        "name": "Mini",
        "official_source": "https://example.com",
        "description": "d",
        "file_categories": ["text"],
        "license": "mit",
        "attribution_requirements": "attr",
        "download_instructions": "dl",
        "status": "registered",
    }
    reg_file = tmp_path / "metadata" / "registry.json"
    reg_file.parent.mkdir(parents=True)
    reg_file.write_text(json.dumps({"datasets": [entry]}), encoding="utf-8")

    reg = load_registry(reg_file)
    assert reg.effective_status("mini", tmp_path) == "registered"

    raw_f = tmp_path / "raw" / "mini" / "a.txt"
    raw_f.parent.mkdir(parents=True)
    raw_f.write_text("hi", encoding="utf-8")
    assert reg.effective_status("mini", tmp_path) == "downloaded"

    proc_f = tmp_path / "processed" / "mini_features.csv"
    proc_f.parent.mkdir(parents=True)
    proc_f.write_text("col\n1\n", encoding="utf-8")
    assert reg.effective_status("mini", tmp_path) == "processed"

    bench_f = tmp_path / "metadata" / "benchmarks" / "mini_benchmarks.jsonl"
    bench_f.parent.mkdir(parents=True)
    bench_f.write_text("{}\n", encoding="utf-8")
    assert reg.effective_status("mini", tmp_path) == "benchmarked"

    train_f = tmp_path / "training_data" / "mini_training.jsonl"
    train_f.parent.mkdir(parents=True)
    train_f.write_text("{}\n", encoding="utf-8")
    assert reg.effective_status("mini", tmp_path) == "training_ready"
