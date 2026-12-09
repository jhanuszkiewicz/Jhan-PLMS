# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml>=0.18"]
# ///
"""postep — zapis prób i wniosków z rozmowy do `~/edu/<przedmiot>/<temat>/postep.yaml`.

Tutor (styl `tutor` w Claude Code) zmienia `postep.yaml` tylko przez to narzędzie:
plik zachowuje komentarze, cudzysłowy i układ, a każda zmiana jest sprawdzana
(numer zadania istnieje, `wynik` i `pomoc` z dozwolonych wartości).

    uv run tools/postep/postep.py proba   ~/edu/analiza/05_pochodne --nr 4 --wynik ok --pomoc brak --uwaga '...'
    uv run tools/postep/postep.py wniosek ~/edu/analiza/05_pochodne --rodzaj niejasne --pojecie 'reguła łańcuchowa' --tresc '...'
    uv run tools/postep/postep.py stan    ~/edu/analiza

Format `lista[].proby` opisuje ~/edu/analiza/README.md. Sekcja `wnioski` jest nowa
(dashboard jej nie czyta, więc jej dodanie niczego nie psuje):

    wnioski:
      - data: 2026-12-08
        rodzaj: niejasne        # pytanie | niejasne | blad | zrozumiane
        pojecie: reguła łańcuchowa
        zadanie: 4              # opcjonalnie
        tresc: nie widzi, kiedy funkcja jest złożona, gdy wewnętrzna to sqrt x

Wnioski tylko dopisujemy. `niejasne` lub `blad` jest otwarte, dopóki dla tego samego
pojęcia nie pojawi się później `zrozumiane`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

WYNIKI = ("ok", "czesciowo", "zle")
POMOC = ("brak", "wskazowka", "odpowiedz", "claude")
RODZAJE = ("pytanie", "niejasne", "blad", "zrozumiane")
OTWIERAJACE = ("niejasne", "blad")
POWTORKI_DNI = (1, 3, 7, 14, 30)  # jak w ~/edu/analiza/README.md
PLIK = "postep.yaml"
DOMYSLNY_ROOT = Path(os.environ.get("EDU_ROOT", Path.home() / "edu"))


class Blad(Exception):
    pass


def _yaml() -> YAML:
    y = YAML()
    y.preserve_quotes = True
    y.width = 4096  # nie łam długich uwag
    y.indent(mapping=2, sequence=4, offset=2)
    # Puste pola jako `null`, tak jak w istniejących plikach (domyślnie ruamel pisze pustkę).
    y.representer.add_representer(
        type(None), lambda r, _: r.represent_scalar("tag:yaml.org,2002:null", "null"))
    return y


def _plik(temat: Path) -> Path:
    p = temat / PLIK if temat.is_dir() else temat
    if p.name != PLIK or not p.exists():
        raise Blad(f"nie ma {PLIK} w {temat}")
    return p


def _wczytaj(p: Path) -> CommentedMap:
    data = _yaml().load(p.read_text(encoding="utf-8"))
    if not isinstance(data, CommentedMap):
        raise Blad(f"{p}: oczekiwano mapy na najwyższym poziomie")
    return data


def _zapisz(p: Path, data: CommentedMap) -> None:
    tmp = p.with_suffix(".yaml.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        _yaml().dump(data, f)
    # Sprawdź, że wynik się wczytuje, zanim podmienisz plik.
    _yaml().load(tmp.read_text(encoding="utf-8"))
    tmp.replace(p)


def _data(s: str | None) -> dt.date:
    if s is None:
        return dt.date.today()
    try:
        return dt.date.fromisoformat(s)
    except ValueError as exc:
        raise Blad(f"zła data {s!r}, oczekiwano RRRR-MM-DD") from exc


def _blok(m: CommentedMap) -> CommentedMap:
    m.fa.set_block_style()
    return m


def _zadanie(data: CommentedMap, nr: int) -> CommentedMap:
    for z in data.get("lista") or []:
        if z.get("nr") == nr:
            return z
    raise Blad(f"nie ma zadania nr {nr} w liście")


# --- polecenia zapisujące ----------------------------------------------------


def dodaj_probe(temat: Path, nr: int, wynik: str, pomoc: str, uwaga: str | None,
                zdjecie: str | None = None, data: str | None = None) -> dict[str, Any]:
    if wynik not in WYNIKI:
        raise Blad(f"wynik musi być jednym z: {', '.join(WYNIKI)}")
    if pomoc not in POMOC:
        raise Blad(f"pomoc musi być jedną z: {', '.join(POMOC)}")
    p = _plik(temat)
    doc = _wczytaj(p)
    z = _zadanie(doc, nr)
    if zdjecie and not (p.parent / zdjecie).exists():
        raise Blad(f"nie ma pliku {zdjecie} w {p.parent}")
    proba = _blok(CommentedMap())
    proba["data"] = _data(data)
    proba["wynik"] = wynik
    proba["pomoc"] = pomoc
    proba["zdjecie"] = zdjecie
    proba["uwaga"] = uwaga
    proby = z.get("proby")
    if not isinstance(proby, CommentedSeq):
        proby = CommentedSeq()
        z["proby"] = proby
    proby.fa.set_block_style()
    _blok(z)  # `{nr: 5, ..., proby: []}` przechodzi na zapis blokowy
    proby.append(proba)
    _zapisz(p, doc)
    return dict(proba)


def dodaj_wniosek(temat: Path, rodzaj: str, tresc: str, pojecie: str | None = None,
                  zadanie: int | None = None, data: str | None = None) -> dict[str, Any]:
    if rodzaj not in RODZAJE:
        raise Blad(f"rodzaj musi być jednym z: {', '.join(RODZAJE)}")
    if not tresc.strip():
        raise Blad("pusta treść wniosku")
    if rodzaj in OTWIERAJACE + ("zrozumiane",) and not pojecie:
        raise Blad(f"rodzaj {rodzaj!r} wymaga --pojecie (inaczej nie da się go potem zamknąć)")
    p = _plik(temat)
    doc = _wczytaj(p)
    if zadanie is not None:
        _zadanie(doc, zadanie)
    w = _blok(CommentedMap())
    w["data"] = _data(data)
    w["rodzaj"] = rodzaj
    if pojecie:
        w["pojecie"] = pojecie
    if zadanie is not None:
        w["zadanie"] = zadanie
    w["tresc"] = tresc.strip()
    lista = doc.get("wnioski")
    if not isinstance(lista, CommentedSeq):
        lista = CommentedSeq()
        doc["wnioski"] = lista
    lista.fa.set_block_style()
    lista.append(w)
    _zapisz(p, doc)
    return dict(w)


# --- widoki ------------------------------------------------------------------


@dataclass
class StanZadania:
    nr: int
    status: str  # nowe | powtorka | opanowane
    termin: dt.date | None


def stan_zadania(z: dict[str, Any], dzis: dt.date) -> StanZadania:
    """Status i termin powtórki wyliczone z prób, wg reguł z ~/edu/analiza/README.md."""
    proby = [p for p in (z.get("proby") or []) if p.get("data")]
    if not proby:
        return StanZadania(z["nr"], "nowe", None)
    proby.sort(key=lambda p: _jako_date(p["data"]))
    ost = proby[-1]
    ost_data = _jako_date(ost["data"])
    if ost.get("wynik") == "ok" and ost.get("pomoc") == "brak":
        seria = 0
        for p in reversed(proby):
            if p.get("wynik") == "ok" and p.get("pomoc") == "brak":
                seria += 1
            else:
                break
        termin = ost_data + dt.timedelta(days=POWTORKI_DNI[min(seria, len(POWTORKI_DNI)) - 1])
        return StanZadania(z["nr"], "powtorka" if termin <= dzis else "opanowane", termin)
    return StanZadania(z["nr"], "powtorka", ost_data + dt.timedelta(days=1))


def _jako_date(v: Any) -> dt.date:
    return v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v))


def otwarte_wnioski(wnioski: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`niejasne`/`blad` bez późniejszego `zrozumiane` dla tego samego pojęcia."""
    otwarte: list[dict[str, Any]] = []
    for i, w in enumerate(wnioski):
        if w.get("rodzaj") not in OTWIERAJACE:
            continue
        klucz = str(w.get("pojecie") or "").strip().lower()
        zamkniete = any(
            v.get("rodzaj") == "zrozumiane" and str(v.get("pojecie") or "").strip().lower() == klucz
            for v in wnioski[i + 1:]
        )
        if not zamkniete:
            otwarte.append(w)
    return otwarte


def _jedna_linia(s: Any, limit: int = 110) -> str:
    t = " ".join(str(s or "").split())
    return t if len(t) <= limit else t[: limit - 1] + "…"


def opis_tematu(p: Path, dzis: dt.date, root: Path) -> str:
    doc = _wczytaj(p)
    lista = doc.get("lista") or []
    stany = [stan_zadania(z, dzis) for z in lista]
    nowe = [s.nr for s in stany if s.status == "nowe"]
    powt = [s.nr for s in stany if s.status == "powtorka"]
    opan = [s.nr for s in stany if s.status == "opanowane"]
    try:
        nazwa = p.parent.relative_to(root)
    except ValueError:
        nazwa = p.parent
    out = [f"## {nazwa} — {doc.get('temat') or ''}".rstrip(" —")]
    out.append(f"   zadania: {len(opan)} opanowane, {len(powt)} do powtórki, {len(nowe)} nowe")
    if powt:
        out.append(f"   do powtórki: {', '.join(map(str, powt))}")
    wnioski = list(doc.get("wnioski") or [])
    for w in otwarte_wnioski(wnioski):
        zad = f" (zad. {w['zadanie']})" if w.get("zadanie") is not None else ""
        out.append(f"   otwarte [{w['rodzaj']}] {w.get('pojecie')}{zad}: {_jedna_linia(w.get('tresc'))}")
    ostatnie_pyt = [w for w in wnioski if w.get("rodzaj") == "pytanie"][-3:]
    for w in ostatnie_pyt:
        out.append(f"   pytanie {w.get('data')}: {_jedna_linia(w.get('tresc'))}")
    return "\n".join(out)


def pliki_postepu(sciezka: Path) -> list[Path]:
    if (sciezka / PLIK).exists():
        return [sciezka / PLIK]
    found = sorted(sciezka.glob(f"*/{PLIK}")) + sorted(sciezka.glob(f"*/*/{PLIK}"))
    return [f for f in found if not any(part.startswith((".", "_")) for part in f.relative_to(sciezka).parts[:-1])]


# --- CLI ---------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="postep", description="Zapis prób i wniosków z nauki do postep.yaml")
    sub = ap.add_subparsers(required=True, metavar="POLECENIE")

    s = sub.add_parser("proba", help="dopisz próbę zadania")
    s.add_argument("temat", type=Path, nargs="?", default=Path("."), help="folder tematu (domyślnie bieżący)")
    s.add_argument("--nr", type=int, required=True)
    s.add_argument("--wynik", required=True, choices=WYNIKI)
    s.add_argument("--pomoc", required=True, choices=POMOC)
    s.add_argument("--uwaga", help="co dokładnie było dobrze/źle, z fragmentem odpowiedzi")
    s.add_argument("--zdjecie", help="ścieżka względem folderu tematu, np. rozwiazania/z4.jpg")
    s.add_argument("--data", help="RRRR-MM-DD, domyślnie dziś")
    s.set_defaults(func=lambda a: dodaj_probe(a.temat, a.nr, a.wynik, a.pomoc, a.uwaga, a.zdjecie, a.data))

    s = sub.add_parser("wniosek", help="dopisz wniosek z rozmowy (pytanie, niejasne pojęcie, błąd, zrozumienie)")
    s.add_argument("temat", type=Path, nargs="?", default=Path("."))
    s.add_argument("--rodzaj", required=True, choices=RODZAJE)
    s.add_argument("--tresc", required=True, help="'-' czyta ze standardowego wejścia")
    s.add_argument("--pojecie", help="nazwa pojęcia; ta sama przy `zrozumiane`, żeby zamknąć wcześniejsze `niejasne`")
    s.add_argument("--zadanie", type=int, help="numer zadania, którego dotyczy")
    s.add_argument("--data")
    s.set_defaults(func=lambda a: dodaj_wniosek(
        a.temat, a.rodzaj, sys.stdin.read() if a.tresc == "-" else a.tresc, a.pojecie, a.zadanie, a.data))

    s = sub.add_parser("stan", help="podsumowanie: zadania do powtórki i otwarte wnioski")
    s.add_argument("sciezka", type=Path, nargs="?", default=DOMYSLNY_ROOT, help="temat, przedmiot albo cały ~/edu")
    s.add_argument("--dzis", help="RRRR-MM-DD, domyślnie dziś")
    s.set_defaults(func=cmd_stan)
    return ap


def cmd_stan(a) -> None:
    dzis = _data(a.dzis)
    pliki = pliki_postepu(a.sciezka)
    if not pliki:
        raise Blad(f"nie znaleziono {PLIK} pod {a.sciezka}")
    root = a.sciezka if len(pliki) > 1 else a.sciezka.parent
    bledy = []
    for p in pliki:
        try:
            print(opis_tematu(p, dzis, root))
        except Exception as exc:  # jeden zepsuty plik nie zasłania reszty
            bledy.append(f"{p}: {exc}")
    for b in bledy:
        print(f"błąd: {b}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        wynik = args.func(args)
    except Blad as exc:
        print(f"błąd: {exc}", file=sys.stderr)
        return 1
    if isinstance(wynik, dict):
        print("zapisano: " + ", ".join(f"{k}={v}" for k, v in wynik.items() if v is not None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
