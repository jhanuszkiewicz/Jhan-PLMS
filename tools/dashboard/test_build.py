import datetime as dt
import re
from pathlib import Path

import build
import pytest


def write(root: Path, rel: str, text: str = "") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


ANALIZA = """\
temat: Zbieżność <jednostajna>
utworzono: 2026-12-05
wyklad: wyklad.pdf
zadania: zadania.pdf
dzialy:
  1: Ciągi funkcyjne
lista:
  - {nr: 1, poziom: 1, dzial: 1, proby: []}
  - nr: 2
    poziom: 2
    dzial: 1
    proby:
      - data: 2026-12-08
        wynik: zle
        pomoc: wskazowka
        zdjecie: "rozwiazania/z 2.jpg"
        uwaga: "<script>alert(1)</script> brak sup"
  - nr: 3
    poziom: 3
    dzial: 1
    proby:
      - {data: 2026-12-09, wynik: ok, pomoc: brak}
"""

ALGEBRA = """\
temat: Macierze
utworzono: 2026-12-06
lista:
  - {nr: 1, poziom: 1, proby: []}
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    base = tmp_path / "edu"
    write(base, "analiza/01_zbieznosc/postep.yaml", ANALIZA)
    write(base, "analiza/01_zbieznosc/wyklad.pdf", "%PDF")
    write(base, "analiza/01_zbieznosc/zadania.pdf", "%PDF")
    write(base, "analiza/01_zbieznosc/rozwiazania/z 2.jpg", "jpg")
    write(base, "analiza/02_zepsuty/postep.yaml", "temat: [oops\nlista: {")
    write(base, "algebra/01_macierze/postep.yaml", ALGEBRA)
    write(base, "algebra_liniowa/materialy/notatki.txt", "no postep.yaml here")
    return base


TODAY = dt.date(2026, 12, 10)


def run(root: Path, out: Path, *extra: str) -> int:
    return build.main(["--root", str(root), "--out", str(out), "--today", "2026-12-10", *extra])


def test_builds_page_with_titles_and_escaping(root, tmp_path, capsys):
    out = tmp_path / "out" / "dashboard.html"
    assert run(root, out) == 0
    html = out.read_text(encoding="utf-8")
    assert "Zbieżność &lt;jednostajna&gt;" in html
    assert "Macierze" in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; brak sup" in html
    assert "Zbieżność <jednostajna>" not in html
    assert "10 grudnia 2026" in html


def test_relative_links_to_files_and_photos(root, tmp_path):
    out = tmp_path / "out" / "dashboard.html"
    run(root, out)
    html = out.read_text(encoding="utf-8")
    rel = "../edu/analiza/01_zbieznosc/"
    assert f'href="{rel}wyklad.pdf"' in html
    assert f'href="{rel}zadania.pdf"' in html
    assert f'href="{rel}rozwiazania/z%202.jpg"' in html  # space is percent-encoded
    assert str(tmp_path) not in html  # no absolute paths leak into the page


def test_default_out_is_inside_root_and_links_are_short(root, capsys):
    assert build.main(["--root", str(root), "--today", "2026-12-10"]) == 0
    html = (root / "dashboard.html").read_text(encoding="utf-8")
    assert 'href="analiza/01_zbieznosc/wyklad.pdf"' in html


def test_missing_attachment_is_not_linked(root, tmp_path):
    (root / "analiza/01_zbieznosc/rozwiazania/z 2.jpg").unlink()
    out = tmp_path / "dashboard.html"
    run(root, out)
    html = out.read_text(encoding="utf-8")
    assert "z%202.jpg" not in html
    assert "brak pliku" in html


def test_broken_topic_shown_as_error_and_reported(root, tmp_path, capsys):
    out = tmp_path / "dashboard.html"
    assert run(root, out) == 0  # still success
    html = out.read_text(encoding="utf-8")
    assert "02_zepsuty" in html and 'class="card error"' in html
    err = capsys.readouterr().err
    assert "warning" in err and "02_zepsuty" in err
    assert "Macierze" in html  # the other topics are unaffected


def test_status_shown_in_page(root, tmp_path):
    out = tmp_path / "dashboard.html"
    run(root, out)
    html = out.read_text(encoding="utf-8")
    # task 2: failed on the 8th -> overdue 1 day; task 3: success on the 9th -> due 10th = today
    assert "zaległość 1 dzień" in html
    assert "termin: dziś" in html
    assert len(re.findall(r'<li class="row"><span class="chip st-do_poprawy"|<li class="row"><a class="chip st-do_poprawy"', html)) == 1


def test_only_output_file_is_written(root, tmp_path):
    before = sorted(p.relative_to(root) for p in root.rglob("*"))
    out = tmp_path / "elsewhere" / "dashboard.html"
    run(root, out)
    assert sorted(p.relative_to(root) for p in root.rglob("*")) == before
    assert not list(out.parent.glob(".*.tmp"))


def test_rebuild_overwrites_output(root, tmp_path):
    out = tmp_path / "dashboard.html"
    out.write_text("old")
    run(root, out)
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_empty_root_builds_empty_page(tmp_path):
    base = tmp_path / "edu"
    base.mkdir()
    out = tmp_path / "dashboard.html"
    assert run(base, out) == 0
    assert "postep.yaml" in out.read_text(encoding="utf-8")


def test_unwritable_output_gives_nonzero_exit(root, tmp_path, capsys):
    blocker = write(tmp_path, "file", "x")
    assert run(root, blocker / "sub" / "dashboard.html") == 1  # parent is a file
    assert "cannot write" in capsys.readouterr().err


def test_missing_root_is_usage_error(tmp_path, capsys):
    assert run(tmp_path / "nope", tmp_path / "d.html") == 2
