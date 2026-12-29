"""Tests for Phase 20 multi-objective regression optimizer."""

from __future__ import annotations

import pytest

from dynacompress.intelligence.optimizer import (
    select_optimal_candidate,
    select_optimal_candidate_guarded,
)


def test_optimizer_objectives_select_distinct_winners() -> None:
    cands = [
        {
            "codec": "zstd",
            "level": 1,
            "pred_ratio": 0.42,
            "pred_comp_mbps": 250.0,
            "pred_decomp_mbps": 400.0,
        },
        {
            "codec": "zstd",
            "level": 6,
            "pred_ratio": 0.31,
            "pred_comp_mbps": 90.0,
            "pred_decomp_mbps": 300.0,
        },
        {
            "codec": "lzma",
            "level": 6,
            "pred_ratio": 0.24,
            "pred_comp_mbps": 8.0,
            "pred_decomp_mbps": 40.0,
        },
    ]

    fast = select_optimal_candidate(cands, objective="FAST")
    assert (fast.codec, fast.level) == ("zstd", 1)

    max_c = select_optimal_candidate(cands, objective="MAX")
    assert (max_c.codec, max_c.level) == ("lzma", 6)

    balanced = select_optimal_candidate(cands, objective="BALANCED")
    assert balanced.codec in {"zstd", "lzma"}


def test_optimizer_validation() -> None:
    sample = [
        {
            "codec": "zstd",
            "level": 1,
            "pred_ratio": 0.5,
            "pred_comp_mbps": 10,
            "pred_decomp_mbps": 20,
        }
    ]
    with pytest.raises(ValueError, match="Unknown objective"):
        select_optimal_candidate(sample, objective="TURBO")

    bad = [
        {
            "codec": "bogus",
            "level": 1,
            "pred_ratio": 0.5,
            "pred_comp_mbps": 10,
            "pred_decomp_mbps": 20,
        }
    ]
    with pytest.raises(ValueError, match="No valid codec"):
        select_optimal_candidate(bad)


def test_guarded_optimizer_rejects_out_of_domain_nan_and_high_uncertainty() -> None:
    good = {
        "codec": "zstd",
        "level": 3,
        "pred_ratio": 0.35,
        "pred_comp_mbps": 120.0,
        "pred_decomp_mbps": 250.0,
        "uncertainty": 0.05,
    }
    # Tiny file (<10 KB) triggers fallback
    r_tiny = select_optimal_candidate_guarded([good], file_size_bytes=512)
    assert r_tiny.used_fallback is True
    assert r_tiny.selected is None

    # Non-finite prediction rejected
    nan_cand = {**good, "pred_ratio": float("nan")}
    r_nan = select_optimal_candidate_guarded([nan_cand], file_size_bytes=50_000)
    assert r_nan.used_fallback is True

    # Physically impossible ratio rejected
    bad_ratio = {**good, "pred_ratio": -0.2}
    r_neg = select_optimal_candidate_guarded([bad_ratio], file_size_bytes=50_000)
    assert r_neg.used_fallback is True

    # Excessive ensemble uncertainty rejected
    uncertain = {**good, "uncertainty": 0.8}
    r_unc = select_optimal_candidate_guarded(
        [uncertain], file_size_bytes=50_000, max_uncertainty=0.25
    )
    assert r_unc.used_fallback is True

    # Valid candidate accepted
    r_ok = select_optimal_candidate_guarded(
        [good], file_size_bytes=50_000, max_uncertainty=0.25
    )
    assert r_ok.used_fallback is False
    assert r_ok.selected is not None
    assert (r_ok.selected.codec, r_ok.selected.level) == ("zstd", 3)


def test_guarded_optimizer_hard_constraints_empty_and_tiebreak() -> None:
    # Empty candidate list -> fallback
    assert select_optimal_candidate_guarded([], file_size_bytes=50_000).used_fallback is True

    cands = [
        {
            "codec": "lzma",
            "level": 6,
            "pred_ratio": 0.25,
            "pred_comp_mbps": 10.0,
            "pred_decomp_mbps": 40.0,
            "pred_memory_mb": 64.0,
        },
        {
            "codec": "zstd",
            "level": 3,
            "pred_ratio": 0.35,
            "pred_comp_mbps": 150.0,
            "pred_decomp_mbps": 300.0,
            "pred_memory_mb": 2.0,
        },
    ]

    # Memory hard constraint filters out lzma
    r_mem = select_optimal_candidate_guarded(
        cands, objective="MAX", file_size_bytes=50_000, max_memory_mb=16.0
    )
    assert r_mem.used_fallback is False
    assert r_mem.selected is not None
    assert r_mem.selected.codec == "zstd"

    # Codec restriction hard constraint
    r_cod = select_optimal_candidate_guarded(
        cands, objective="FAST", file_size_bytes=50_000, allowed_codecs={"lzma"}
    )
    assert r_cod.used_fallback is False
    assert r_cod.selected is not None
    assert r_cod.selected.codec == "lzma"

    # Level restriction rejects all -> fallback
    r_lvl = select_optimal_candidate_guarded(
        cands,
        file_size_bytes=50_000,
        allowed_levels={"zstd": (1, 1), "lzma": (0, 0)},
    )
    assert r_lvl.used_fallback is True

    # Deterministic tie-breaking regardless of input order
    t1 = {
        "codec": "zstd",
        "level": 1,
        "pred_ratio": 0.4,
        "pred_comp_mbps": 100.0,
        "pred_decomp_mbps": 200.0,
    }
    t2 = {
        "codec": "gzip",
        "level": 1,
        "pred_ratio": 0.4,
        "pred_comp_mbps": 100.0,
        "pred_decomp_mbps": 200.0,
    }
    a = select_optimal_candidate_guarded([t1, t2], file_size_bytes=50_000)
    b = select_optimal_candidate_guarded([t2, t1], file_size_bytes=50_000)
    assert a.selected is not None and b.selected is not None
    assert (a.selected.codec, a.selected.level) == (b.selected.codec, b.selected.level)
