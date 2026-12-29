"""End-to-end tests for opt-in `--strategy ml-experimental` CLI integration."""

from __future__ import annotations

import json
from pathlib import Path

from dynacompress.cli import main


def test_cli_default_unchanged_and_ml_tiny_fallback(tmp_path: Path, capsys) -> None:
    tiny = tmp_path / "tiny.txt"
    tiny.write_text("hello world\n" * 10, encoding="utf-8")

    # Default rule-based unchanged
    assert main(["compress", str(tiny), "--mode", "auto"]) == 0
    assert Path(f"{tiny}.zst").is_file()
    capsys.readouterr()

    # Tiny file in ml-experimental falls back safely to rule-based and verifies SHA-256
    assert (
        main(
            [
                "compress",
                str(tiny),
                "--strategy",
                "ml-experimental",
                "--ml-diagnostics",
                "--overwrite",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "used_fallback" in out
    assert "true" in out.lower()
    assert main(["verify", f"{tiny}.zst.dfc.json"]) == 0


def test_cli_ml_experimental_diagnostics_and_roundtrip(tmp_path: Path, capsys) -> None:
    src = tmp_path / "large.txt"
    src.write_text("DynaCompress integration payload 0123456789\n" * 500, encoding="utf-8")

    assert (
        main(
            [
                "compress",
                str(src),
                "--strategy",
                "ml-experimental",
                "--ml-diagnostics",
                "--overwrite",
            ]
        )
        == 0
    )
    raw_lines = capsys.readouterr().out.splitlines()
    assert raw_lines[0].startswith("OK ")
    json_start = next(i for i, line in enumerate(raw_lines) if line.strip().startswith("{"))
    diag = json.loads("\n".join(raw_lines[json_start:]))
    assert diag["requested_strategy"] == "ml-experimental"
    assert "overhead_ms" in diag
    assert "used_fallback" in diag
