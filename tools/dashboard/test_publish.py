import re
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import publish
import pytest
from test_build import ANALIZA, ALGEBRA, write


@pytest.fixture
def root(tmp_path: Path) -> Path:
    base = tmp_path / "edu"
    write(base, "analiza/01_zbieznosc/postep.yaml", ANALIZA)
    write(base, "analiza/01_zbieznosc/wyklad.pdf", "%PDF")
    write(base, "analiza/01_zbieznosc/zadania.pdf", "%PDF")
    write(base, "analiza/01_zbieznosc/rozwiazania/z 2.jpg", "jpg")
    write(base, "analiza/01_zbieznosc/prywatne.txt", "not linked")
    write(base, "analiza/02_zepsuty/postep.yaml", "temat: [oops\nlista: {")
    write(base, "algebra/01_macierze/postep.yaml", ALGEBRA)
    return base


def run(root: Path, site: Path, *extra: str, runner=None) -> int:
    argv = ["--root", str(root), "--site", str(site), "--today", "2026-12-10", *extra]
    return publish.main(argv, run=runner) if runner else publish.main(argv)


def local_hrefs(html: str) -> set[str]:
    return {unquote(h) for h in re.findall(r'(?:href|src)="([^"#][^"]*)"', html)}


def test_dry_run_builds_page_and_copies_only_linked_files(root, tmp_path):
    site = tmp_path / "site"
    assert run(root, site, "--dry-run") == 0
    html = (site / "index.html").read_text(encoding="utf-8")
    assert "Zbieżność &lt;jednostajna&gt;" in html
    assert (site / "analiza/01_zbieznosc/rozwiazania/z 2.jpg").read_text() == "jpg"
    assert not (site / "analiza/01_zbieznosc/prywatne.txt").exists()
    assert not (site / "analiza/01_zbieznosc/postep.yaml").exists()
    assert "noindex" in (site / "_headers").read_text()


def test_every_link_in_page_points_to_a_published_file(root, tmp_path):
    site = tmp_path / "site"
    run(root, site, "--dry-run")
    hrefs = local_hrefs((site / "index.html").read_text(encoding="utf-8"))
    assert hrefs == {"analiza/01_zbieznosc/wyklad.pdf", "analiza/01_zbieznosc/zadania.pdf", "analiza/01_zbieznosc/rozwiazania/z 2.jpg"}
    assert all((site / h).is_file() for h in hrefs)
    assert str(tmp_path) not in (site / "index.html").read_text(encoding="utf-8")


def test_rebuild_removes_stale_files(root, tmp_path):
    site = tmp_path / "site"
    run(root, site, "--dry-run")
    (root / "analiza/01_zbieznosc/rozwiazania/z 2.jpg").unlink()
    run(root, site, "--dry-run")
    assert not (site / "analiza/01_zbieznosc/rozwiazania").exists()


def test_refuses_to_wipe_foreign_folder(root, tmp_path, capsys):
    site = tmp_path / "mine"
    write(site, "important.txt", "keep")
    assert run(root, site, "--dry-run") == 1
    assert (site / "important.txt").read_text() == "keep"
    assert "not made by publish.py" in capsys.readouterr().err


def test_file_outside_root_is_not_published(root, tmp_path, capsys):
    write(tmp_path, "secret.jpg", "x")
    text = ANALIZA.replace('"rozwiazania/z 2.jpg"', '"../../../secret.jpg"')
    write(root, "analiza/01_zbieznosc/postep.yaml", text)
    site = tmp_path / "site"
    assert run(root, site, "--dry-run") == 0
    assert not list(site.rglob("secret.jpg"))
    assert "outside the root" in capsys.readouterr().err


def test_large_file_is_skipped(root, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(publish, "MAX_FILE_BYTES", 2)
    site = tmp_path / "site"
    assert run(root, site, "--dry-run") == 0
    assert not (site / "analiza/01_zbieznosc/wyklad.pdf").exists()
    assert "25 MiB" in capsys.readouterr().err


def test_deploy_runs_wrangler_on_site(root, tmp_path):
    calls = []

    def fake(cmd, check):
        calls.append(cmd)
        return SimpleNamespace(returncode=0)

    site = tmp_path / "site"
    assert run(root, site, "--project", "nauka", runner=fake) == 0
    (cmd,) = calls
    assert cmd[:5] == ["npx", "--yes", "wrangler@4", "pages", "deploy"]
    assert cmd[5] == str(site) and "--project-name" in cmd and cmd[cmd.index("--project-name") + 1] == "nauka"
    assert cmd[cmd.index("--branch") + 1] == "main"


def test_deploy_failure_gives_exit_3(root, tmp_path):
    assert run(root, tmp_path / "site", runner=lambda cmd, check: SimpleNamespace(returncode=1)) == 3


def test_missing_npx_gives_exit_3(root, tmp_path, capsys):
    def missing(cmd, check):
        raise FileNotFoundError

    assert run(root, tmp_path / "site", runner=missing) == 3
    assert "Node.js" in capsys.readouterr().err


def test_missing_root_is_usage_error(tmp_path):
    assert run(tmp_path / "nope", tmp_path / "site", "--dry-run") == 2
