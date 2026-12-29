# Phase 21.12 — Packaging Configuration Audit

**Date:** 2026-12-29  
**Inspected:** `pyproject.toml`, `src/dynacompress/__init__.py`, `src/dynacompress/intelligence/__init__.py`, `dist/`

---

## 1. Package Discovery & Contents

- `[tool.setuptools.packages.find]` uses `where = ["src"]`, which discovers:
  - `dynacompress` (`cli.py`, `engine.py`, `codecs.py`, `strategy.py`, `detector.py`, `dictionary.py`, `manifest.py`, `security.py`, `benchmark.py`, `exceptions.py`)
  - `dynacompress.intelligence` (`eligibility.py`, `ml_predictor.py`, `optimizer.py`, `features.py`, `benchmarker.py`, `downloader.py`, `registry.py`, `training.py`)
- No `setup.py`, `setup.cfg`, or `MANIFEST.in` is needed or present; `pyproject.toml` (`setuptools.build_meta`) is the single source of truth.

---

## 2. Runtime vs Optional Dependencies

- **Core runtime (`dependencies`):** `zstandard>=0.22.0`, `brotli>=1.1.0`. Verified that `dynacompress.__init__`, `cli.py`, `engine.py`, `codecs.py`, `strategy.py`, and `intelligence/__init__.py` do **not** import `scikit-learn`, `joblib`, or `numpy` at top-level.
- **Optional ML (`[project.optional-dependencies].ml`):** Added `ml = ["scikit-learn", "joblib", "numpy"]` to `pyproject.toml`. These are only imported when `--strategy ml-experimental` or `inspect-strategy` / `eligibility.py` / `ml_predictor.py` is invoked.

---

## 3. Model Artifact Handling

- Phase 21.4 trained models (`models/phase21_4/gradient_boosting_*.joblib` + `phase21_4_evaluation.json`) live at the repository root (`models/phase21_4/`) rather than inside `src/dynacompress/`.
- Installing the wheel (`pip install dynacompress[ml]`) provides the Python package and `dfc` CLI; to use `--strategy ml-experimental`, run `dfc` from a working directory containing `models/phase21_4/` (otherwise `evaluate_ml_eligibility()` safely falls back to `rule-based` with a recorded reason).
