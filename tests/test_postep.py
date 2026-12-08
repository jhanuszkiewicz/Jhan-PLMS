"""tools/postep/postep.py — zapis prób i wniosków do postep.yaml.

Wymaga ruamel.yaml (narzędzie deklaruje je w nagłówku skryptu, nie w pyproject):
    uv run --with ruamel.yaml pytest tests/test_postep.py
"""

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip("ruamel.yaml")

_spec = importlib.util.spec_from_file_location(
    "postep", Path(__file__).resolve().parents[1] / "tools" / "postep" / "postep.py")
postep = importlib.util.module_from_spec(_spec)
sys.modules["postep"] = postep
_spec.loader.exec_module(postep)

POSTEP = """\
# Postęp w temacie. Format: ../README.md
temat: Pochodne
utworzono: 2026-12-07
wyklad: null
tex: null            # komentarz zostaje
dzialy:
  1: 'Wzory podstawowe'
lista:
  - {nr: 1, poziom: 1, dzial: 1, proby: []}
  - nr: 2
    poziom: 1
    dzial: 1
    proby:
      - data: 2026-12-06
        wynik: zle
        pomoc: brak
        zdjecie: null
        uwaga: 'h zle: x^2*x^(1/2) -> x'
"""


@pytest.fixture
def temat(tmp_path: Path) -> Path:
    d = tmp_path / "analiza" / "05_pochodne"
    d.mkdir(parents=True)
    (d / "postep.yaml").write_text(POSTEP, encoding="utf-8")
    return d


def _load(temat: Path):
    return yaml.safe_load((temat / "postep.yaml").read_text(encoding="utf-8"))


def test_proba_keeps_existing_text_and_appends(temat):
    postep.dodaj_probe(temat, 1, "czesciowo", "wskazowka", "a ok; b: 'zły znak'", data="2026-12-08")
    text = (temat / "postep.yaml").read_text(encoding="utf-8")
    assert text.startswith("# Postęp w temacie. Format: ../README.md\n")
    assert "tex: null            # komentarz zostaje" in text
    assert "uwaga: 'h zle: x^2*x^(1/2) -> x'" in text
    z1 = _load(temat)["lista"][0]
    assert z1["proby"] == [{"data": dt.date(2026, 12, 8), "wynik": "czesciowo", "pomoc": "wskazowka",
                            "zdjecie": None, "uwaga": "a ok; b: 'zły znak'"}]


def test_proba_rejects_unknown_task_and_values(temat):
    before = (temat / "postep.yaml").read_text(encoding="utf-8")
    with pytest.raises(postep.Blad):
        postep.dodaj_probe(temat, 99, "ok", "brak", None)
    with pytest.raises(postep.Blad):
        postep.dodaj_probe(temat, 1, "dobrze", "brak", None)
    with pytest.raises(postep.Blad):
        postep.dodaj_probe(temat, 1, "ok", "brak", None, zdjecie="rozwiazania/z1.jpg")
    assert (temat / "postep.yaml").read_text(encoding="utf-8") == before


def test_wnioski_open_until_understood(temat):
    postep.dodaj_wniosek(temat, "niejasne", "nie widzi złożenia", pojecie="Reguła łańcuchowa", zadanie=2)
    postep.dodaj_wniosek(temat, "pytanie", "czemu (x^e)' to nie x^e ln x?")
    postep.dodaj_wniosek(temat, "blad", "dodaje zamiast mnożyć", pojecie="potęgi")
    wnioski = _load(temat)["wnioski"]
    assert [w["rodzaj"] for w in wnioski] == ["niejasne", "pytanie", "blad"]
    assert {w["pojecie"] for w in postep.otwarte_wnioski(wnioski)} == {"Reguła łańcuchowa", "potęgi"}

    postep.dodaj_wniosek(temat, "zrozumiane", "sam rozpoznał złożenie w 5c", pojecie="reguła łańcuchowa")
    assert [w["pojecie"] for w in postep.otwarte_wnioski(_load(temat)["wnioski"])] == ["potęgi"]


def test_wniosek_requires_concept_for_closable_kinds(temat):
    with pytest.raises(postep.Blad):
        postep.dodaj_wniosek(temat, "niejasne", "coś")


def test_stan_zadania_follows_review_rules():
    dzis = dt.date(2026, 12, 10)
    z = {"nr": 1, "proby": []}
    assert postep.stan_zadania(z, dzis).status == "nowe"
    z = {"nr": 1, "proby": [{"data": dt.date(2026, 12, 9), "wynik": "ok", "pomoc": "wskazowka"}]}
    assert postep.stan_zadania(z, dzis) == postep.StanZadania(1, "powtorka", dt.date(2026, 12, 10))
    z = {"nr": 1, "proby": [{"data": dt.date(2026, 12, 6), "wynik": "ok", "pomoc": "brak"},
                            {"data": dt.date(2026, 12, 8), "wynik": "ok", "pomoc": "brak"}]}
    assert postep.stan_zadania(z, dzis) == postep.StanZadania(1, "opanowane", dt.date(2026, 12, 11))


def test_cli_stan_lists_due_tasks_and_open_insights(temat, capsys):
    postep.dodaj_wniosek(temat, "niejasne", "nie widzi złożenia", pojecie="reguła łańcuchowa")
    assert postep.main(["stan", str(temat.parent.parent), "--dzis", "2026-12-08"]) == 0
    out = capsys.readouterr().out
    assert "analiza/05_pochodne — Pochodne" in out
    assert "do powtórki: 2" in out
    assert "otwarte [niejasne] reguła łańcuchowa" in out
