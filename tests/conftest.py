import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "catalog"


@pytest.fixture
def catalog_copy(tmp_path: Path) -> Path:
    """Writable copy of the real catalog for tests that break it on purpose."""
    dst = tmp_path / "catalog"
    shutil.copytree(CATALOG, dst)
    return dst


@pytest.fixture
def plms(tmp_path: Path, capsys, monkeypatch):
    """Run the CLI against the real catalog and a fresh data dir; returns (code, stdout, stderr)."""
    from plms.cli import main

    data = tmp_path / "data"
    monkeypatch.delenv("PLMS_SESSION", raising=False)
    monkeypatch.setenv("PLMS_TS", "2026-11-26T12:00:00+01:00")

    def run(*args: str, catalog: Path = CATALOG):
        capsys.readouterr()
        code = main(["--catalog", str(catalog), "--data", str(data), *args])
        out = capsys.readouterr()
        return code, out.out.strip(), out.err.strip()

    run.data = data
    return run
