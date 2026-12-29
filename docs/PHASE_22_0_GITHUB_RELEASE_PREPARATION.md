# Phase 22.0 — GitHub Release Preparation & Checklist (`v0.1.0`)

**Date:** 2026-12-29  
**Package:** `dynacompress` `0.1.0`  
**Status:** Release-prepared; awaiting Git initialization, `LICENSE` file addition, and user authorization to commit/tag/publish.

---

## 1. Repository & Artifact Audit Summary

- **Version consistency:** `0.1.0` confirmed across `pyproject.toml`, `src/dynacompress/__init__.py`, `dist/dynacompress-0.1.0-py3-none-any.whl` (`METADATA`), `dist/dynacompress-0.1.0.tar.gz`, and `README.md`.
- **Release artifacts verified:**
  - `dist/dynacompress-0.1.0-py3-none-any.whl`: `57,774 B`, SHA-256 `5ae2501b572b4fda...`, `26` files (includes `dynacompress/intelligence/eligibility.py`).
  - `dist/dynacompress-0.1.0.tar.gz`: `63,487 B`, SHA-256 `8cd7ed2971ecd443...`, `54` entries.
- **CI/CD workflows present:** `.github/workflows/ci.yml` (Ruff + multi-OS Python `3.10`/`3.12`/`3.13` matrix) and `.github/workflows/release.yml` (triggers on `v*` tags, builds & attaches `dist/*`).
- **Missing prerequisites identified:**
  1. **No Git repository initialized:** Neither `DynaCompress/.git` nor workspace-root `.git` exists yet.
  2. **Missing `LICENSE` file:** `pyproject.toml` (`license = "MIT"`) and `README.md` declare MIT, but `DynaCompress/LICENSE` is not present on disk.

---

## 2. GitHub Release Checklist

### A. GitHub Repository Readiness
- [ ] Add `DynaCompress/LICENSE` (MIT License text).
- [ ] Initialize Git repository (`git init` inside `DynaCompress/`), verify `.gitignore` excludes `.venv/`, `dist/`, `datasets/raw/*`, `datasets/processed/*`, `datasets/training_data/*`, and `*.dfc.json`.
- [ ] Stage and commit release-ready files (`git add .` && `git commit -m "Release v0.1.0"`).
- [ ] Add GitHub remote (`git remote add origin <repo-url>`) and push `main` branch (`git push -u origin main`).
- [ ] Confirm `.github/workflows/ci.yml` passes on GitHub Actions.

### B. Tag Creation
- [ ] Verify no `v0.1.0` tag exists (`git tag -l v0.1.0`).
- [ ] Create annotated tag: `git tag -a v0.1.0 -m "DynaCompress v0.1.0"`.
- [ ] Push tag to GitHub: `git push origin v0.1.0` (note: pushing `v*` triggers `.github/workflows/release.yml`).

### C. Release Creation & Asset Attachment
- [ ] Use [PHASE_22_0_GITHUB_RELEASE_NOTES.md](file:///c:/Users/91945/Downloads/IIP%20Projects%20-%20DSA-20261228T193938Z-1-001/DynaCompress/docs/PHASE_22_0_GITHUB_RELEASE_NOTES.md) as the GitHub Release body for tag `v0.1.0`.
- [ ] Verify `dist/dynacompress-0.1.0-py3-none-any.whl` and `dist/dynacompress-0.1.0.tar.gz` (plus their SHA-256 checksums) are attached to the GitHub Release.

### D. PyPI Publication Prerequisites (Optional / When Authorized)
- [ ] Configure PyPI Trusted Publisher (OIDC) or `TWINE_API_TOKEN` for `dynacompress`.
- [ ] Upload to TestPyPI first (`python -m twine upload --repository testpypi dist/*`) and verify install.
- [ ] Upload to PyPI (`python -m twine upload dist/*`) only after explicit authorization.

### E. Post-Release Installation Verification
- [ ] Create a fresh virtual environment outside the repo.
- [ ] Run `pip install dynacompress==0.1.0` (or from release wheel URL).
- [ ] Verify `dfc --version` (`dynacompress 0.1.0`), `dfc codecs`, and a compress/verify/decompress round trip.
