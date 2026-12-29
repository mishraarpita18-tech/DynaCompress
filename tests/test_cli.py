"""CLI end-to-end tests for `dfc`."""

from __future__ import annotations

import json
from pathlib import Path

from dynacompress.cli import main


def test_cli_detect_codecs_and_roundtrip(tmp_path: Path, capsys) -> None:
    assert main(["codecs"]) == 0
    codecs_out = json.loads(capsys.readouterr().out)
    assert codecs_out["gzip"] is True

    src = tmp_path / "sample.txt"
    src.write_text("cli integration test line\n" * 300, encoding="utf-8")

    assert main(["detect", str(src)]) == 0
    det = json.loads(capsys.readouterr().out)
    assert det["plan"]["codec"] == "zstd"

    assert main(["compress", str(src), "--mode", "auto"]) == 0
    out_zst = Path(f"{src}.zst")
    assert out_zst.is_file()
    assert main(["verify", f"{out_zst}.dfc.json"]) == 0

    restored = tmp_path / "sample.restored.txt"
    assert main(["decompress", str(out_zst), "-o", str(restored)]) == 0
    assert restored.read_bytes() == src.read_bytes()


def test_cli_archive_and_extract(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    folder.mkdir()
    (folder / "one.log").write_text("entry\n" * 100, encoding="utf-8")

    arc = tmp_path / "logs.tar.zst"
    assert main(["archive", str(folder), "-o", str(arc), "--verify"]) == 0
    assert arc.is_file()

    dest = tmp_path / "restored_logs"
    assert main(["extract", str(arc), "-o", str(dest)]) == 0
    assert (dest / "logs" / "one.log").read_bytes() == (folder / "one.log").read_bytes()


def test_cli_ndjson_and_error_exit_code(tmp_path: Path) -> None:
    nd = tmp_path / "events.ndjson"
    nd.write_text('{"a":1}\n' * 120, encoding="utf-8")
    assert main(["ndjson", str(nd), "--lines-per-frame", "50"]) == 0
    assert main(["verify", f"{nd}.zst.dfc.json"]) == 0

    assert main(["compress", str(tmp_path / "does_not_exist.txt")]) == 1
