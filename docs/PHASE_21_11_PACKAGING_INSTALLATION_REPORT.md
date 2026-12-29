# Phase 21.11.8 — Packaging and Installation Validation Report

**Date:** 2026-12-29  
**Configuration Inspected:** `DynaCompress/pyproject.toml` (`setuptools.build_meta`, `dynacompress 0.1.0`, `requires-python >= 3.10`)

---

## 1. Packaging Support Matrix

| Capability | Configured / Supported | Observed Status |
|---|---|---|
| Wheel & sdist metadata (`pyproject.toml`) | Yes (`[build-system]`, `[project]`) | Present (`setuptools>=69.0`, `wheel`) |
| Console entry point (`dfc`) | Yes (`dynacompress.cli:main`) | Installed & working (`dfc.exe` in `.venv` and clean venv) |
| Fresh wheel/sdist build (`python -m build`) | Requires PyPI or local `setuptools` | Blocked in offline sandbox (`build` isolated env cannot fetch `setuptools`; `--no-isolation` fails as `setuptools` is not in `.venv`). |
| Existing `dist/` artifacts | `dynacompress-0.1.0-py3-none-any.whl` (`25,038 B`), `dynacompress-0.1.0.tar.gz` (`26,560 B`) | **Stale:** built pre-Phase 16 (`16` files; excludes `intelligence/eligibility.py` and `models/phase21_4/`). |
| Clean venv install (`pip install --no-deps --no-index`) | Yes | **PASS:** `dfc --help` (0), `dfc codecs` (0), `import dynacompress` (`0.1.0`), `gzip` round-trip exact byte match (`true`). |

---

## 2. Dependency, Package-Data & Cross-Directory Findings

1. **Runtime dependencies (`pyproject.toml`):** Declares `zstandard>=0.22.0` and `brotli>=1.1.0`. In a `--no-deps` clean venv, stdlib codecs (`gzip`, `bz2`, `lzma`, `store`) work cleanly and `dfc codecs` reports `"zstd": false, "brotli": false`.
2. **Optional ML dependencies:** `scikit-learn`, `joblib`, and `numpy` are used by `dynacompress.intelligence.eligibility` and `ml_predictor.py` (`eligibility.py` imports `joblib` and `numpy` at top level), but are not declared in `[project.optional-dependencies]` (e.g., `ml = [...]`).
3. **Model artifact availability & CWD:** `models/phase21_4/` is not bundled as package data in `pyproject.toml`, and `cli._resolve_ml_experimental()` resolves `Path("models/phase21_4")` relative to the current working directory. Running `dfc --strategy ml-experimental` from outside the repository root safely falls back to `rule-based`.

---

## 3. Recommendation

Rebuild `dist/dynacompress-0.1.0.{whl,tar.gz}` in an environment with `setuptools` available before tagging a release, and optionally declare `[project.optional-dependencies] ml = ["scikit-learn>=1.5", "joblib>=1.4", "numpy>=1.26"]` if ML-experimental is distributed in the wheel.
