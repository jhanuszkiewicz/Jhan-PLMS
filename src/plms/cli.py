"""plms — command-line interface to the catalog and the learner's event log.

The tutor changes learner data only through these commands; each new event is
validated together with the whole log before it is appended.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

import yaml

from . import derive
from .catalog import Catalog, criterion_competency, load_catalog, validate_catalog
from .events import RESULTS, append_event, load_events, next_id, now_ts, validate_events

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = REPO_ROOT / "catalog"
DEFAULT_DATA = Path.home() / "edu" / "plms-data"


class CliError(Exception):
    pass


class _BlockDumper(yaml.SafeDumper):
    """Dump multi-line strings as YAML block scalars (|), like the catalog files."""


def _str_representer(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_BlockDumper.add_representer(str, _str_representer)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args) or 0
    except CliError as exc:
        print(f"błąd: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="plms", description="Jhan-PLMS: katalog kompetencji i dziennik prób")
    p.add_argument("--catalog", type=Path, default=Path(os.environ.get("PLMS_CATALOG", DEFAULT_CATALOG)))
    p.add_argument("--data", type=Path, default=Path(os.environ.get("PLMS_DATA", DEFAULT_DATA)))
    p.add_argument("--ts", default=os.environ.get("PLMS_TS"), help="znacznik czasu zdarzenia (ISO 8601); domyślnie teraz")
    p.add_argument("--session", default=os.environ.get("PLMS_SESSION"), help="identyfikator sesji nauki")
    sub = p.add_subparsers(required=True, metavar="COMMAND")

    s = sub.add_parser("validate", help="sprawdź katalog i dziennik")
    s.set_defaults(func=cmd_validate)

    s = sub.add_parser("show", help="pokaż element katalogu")
    s.add_argument("id")
    s.add_argument("--no-solution", action="store_true", help="widok ucznia: tylko tytuł, polecenie i dozwolona pomoc (bez kryteriów, metod i rozwiązania)")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("start", help="rozpocznij próbę zadania")
    s.add_argument("task")
    s.set_defaults(func=cmd_start)

    for name, help_ in (("response", "zapisz odpowiedź ucznia"), ("hint", "zapisz udzieloną wskazówkę")):
        s = sub.add_parser(name, help=help_)
        s.add_argument("attempt")
        s.add_argument("text", help="treść; '-' czyta ze standardowego wejścia")
        s.set_defaults(func=cmd_text_event, event_type=name)

    s = sub.add_parser("end", help="zakończ próbę")
    s.add_argument("attempt")
    s.set_defaults(func=cmd_end)

    s = sub.add_parser("observe", help="zapisz obserwację dla kryterium")
    s.add_argument("attempt")
    s.add_argument("--criterion", required=True)
    s.add_argument("--evidence", required=True, help="id odpowiedzi, na której opiera się obserwacja")
    s.add_argument("--result", required=True, choices=RESULTS)
    s.add_argument("--excerpt", required=True, help="fragment odpowiedzi")
    s.add_argument("--method", help="metoda użyta przez ucznia, jeśli znana")
    s.add_argument("--note")
    s.add_argument("--misconception")
    s.add_argument("--rater", default="tutor")
    s.set_defaults(func=cmd_observe)

    s = sub.add_parser("revise", help="nowa interpretacja istniejącej obserwacji")
    s.add_argument("observation")
    s.add_argument("--reason", required=True)
    s.add_argument("--result", choices=RESULTS)
    s.add_argument("--method")
    s.add_argument("--excerpt")
    s.add_argument("--note")
    s.add_argument("--misconception")
    s.add_argument("--rater", default="tutor")
    s.set_defaults(func=cmd_revise)

    s = sub.add_parser("recommend", help="zapisz rekomendację kolejnego kroku")
    s.add_argument("--competency", required=True)
    s.add_argument("--task", required=True)
    s.add_argument("--rationale", required=True)
    s.add_argument("--refs", required=True, help="id obserwacji, oddzielone przecinkami")
    s.add_argument("--hypothesis", action="append", default=[], help="hipoteza (można powtórzyć)")
    s.add_argument("--decides", help="jakie odpowiedzi rozstrzygną między hipotezami")
    s.set_defaults(func=cmd_recommend)

    s = sub.add_parser("status", help="stan kompetencji z odwołaniem do obserwacji")
    s.add_argument("competency", nargs="?")
    s.add_argument("--all", action="store_true", help="pokaż też kompetencje bez obserwacji")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("next", help="co dalej: ostatnia rekomendacja i jej uzasadnienie")
    s.set_defaults(func=cmd_next)

    s = sub.add_parser("graph", help="graf pojęć i kompetencji w formacie Mermaid")
    s.add_argument("--concepts-only", action="store_true")
    s.set_defaults(func=cmd_graph)

    return p


# --- helpers -----------------------------------------------------------------


def _catalog(args) -> Catalog:
    cat, errors = load_catalog(args.catalog)
    if errors:
        raise CliError("katalog nie wczytał się:\n  " + "\n  ".join(errors))
    return cat


def _events(args) -> list[dict[str, Any]]:
    events, errors = load_events(args.data)
    if errors:
        raise CliError("dziennik nie wczytał się:\n  " + "\n  ".join(errors))
    return events


def _append(args, cat: Catalog, events: list[dict[str, Any]], etype: str, **fields: Any) -> dict[str, Any]:
    ev: dict[str, Any] = {"id": next_id(events), "ts": args.ts or now_ts(), "type": etype}
    if args.session:
        ev["session"] = args.session
    ev.update({k: v for k, v in fields.items() if v is not None})
    old_errors, _ = validate_events(cat, events)
    new_errors, _ = validate_events(cat, events + [ev])
    added = [e for e in new_errors if e not in old_errors]
    if added:
        raise CliError("zdarzenie odrzucone:\n  " + "\n  ".join(added))
    append_event(args.data, ev)
    return ev


def _text(value: str) -> str:
    return sys.stdin.read().strip() if value == "-" else value


def _find(events: list[dict[str, Any]], id_: str) -> dict[str, Any] | None:
    return next((e for e in events if e.get("id") == id_), None)


def _one_line(text: str | None, limit: int = 100) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _describe_obs(cat: Catalog, o: dict[str, Any], indent: str = "") -> str:
    mark = {"pass": "✓", "partial": "~", "fail": "✗"}[o["result"]]
    how = "po wskazówce" if o["assisted"] else "samodzielnie"
    crit = cat.criterion(o["task"], o["criterion"]) or {}
    parts = [f"{o['id']} {o['task']}/{o['criterion']} {mark} {how}"]
    if crit.get("description"):
        parts.append(f"   kryterium: {_one_line(crit['description'])}")
    parts.append(f"   fragment ({o['evidence']}): {_one_line(o['excerpt'])}")
    for h in o["hints"]:
        parts.append(f"   wskazówka ({h['id']}): {_one_line(h['text'])}")
    if o.get("misconception"):
        parts.append(f"   typowy błąd: {o['misconception']}")
    if o.get("note"):
        parts.append(f"   uwaga: {_one_line(o['note'])}")
    if o["revisions"]:
        parts.append(f"   zrewidowana: {', '.join(r['id'] for r in o['revisions'])}")
    return "\n".join(indent + p for p in parts)


# --- commands ----------------------------------------------------------------


def cmd_validate(args) -> int:
    cat, load_errors = load_catalog(args.catalog)
    errors, warnings = validate_catalog(cat)
    errors = load_errors + errors
    events, ev_load_errors = load_events(args.data)
    ev_errors, ev_warnings = validate_events(cat, events)
    errors += ev_load_errors + ev_errors
    warnings += ev_warnings
    for w in warnings:
        print(f"ostrzeżenie: {w}")
    for e in errors:
        print(f"błąd: {e}")
    counts = {k: len(cat.of_kind(k)) for k in ("concept", "competency", "task", "misconception")}
    print(
        f"katalog: {counts['concept']} pojęć, {counts['competency']} kompetencji, "
        f"{counts['task']} zadań, {counts['misconception']} typowych błędów; dziennik: {len(events)} zdarzeń"
    )
    print("OK" if not errors else f"{len(errors)} błędów")
    return 1 if errors else 0


def cmd_show(args) -> int:
    cat = _catalog(args)
    e = cat.get(args.id)
    if e is None:
        raise CliError(f"nie ma elementu {args.id!r}")
    data = dict(e)
    if args.no_solution and cat.kinds[args.id] == "task":
        # Widok ucznia: wynik trafia do TUI, który Jakub widzi w trakcie próby, więc nic
        # poza poleceniem — opisy kryteriów i metod też bywają wskazówką.
        data = {k: data[k] for k in ("id", "title", "prompt", "allowed_help") if k in data}
    print(f"# {cat.kinds[args.id]}: {args.id}  ({cat.paths[args.id].relative_to(args.catalog.parent)})")
    print(yaml.dump(data, Dumper=_BlockDumper, allow_unicode=True, sort_keys=False, width=100).rstrip())
    return 0


def cmd_start(args) -> int:
    cat, events = _catalog(args), _events(args)
    task = cat.get(args.task, "task")
    if task is None:
        raise CliError(f"nie ma zadania {args.task!r}")
    ev = _append(args, cat, events, "attempt_start", task=args.task, task_rev=task["rev"])
    print(ev["id"])
    return 0


def cmd_text_event(args) -> int:
    cat, events = _catalog(args), _events(args)
    ev = _append(args, cat, events, args.event_type, attempt=args.attempt, text=_text(args.text))
    print(ev["id"])
    return 0


def cmd_end(args) -> int:
    cat, events = _catalog(args), _events(args)
    ev = _append(args, cat, events, "attempt_end", attempt=args.attempt)
    print(ev["id"])
    return 0


def cmd_observe(args) -> int:
    cat, events = _catalog(args), _events(args)
    att = _find(events, args.attempt)
    if att is None or att.get("type") != "attempt_start":
        raise CliError(f"nie ma próby {args.attempt!r}")
    crit = cat.criterion(att["task"], args.criterion)
    if crit is None:
        raise CliError(f"zadanie {att['task']} nie ma kryterium {args.criterion!r}")
    competency = criterion_competency(crit, args.method)
    ev = _append(
        args, cat, events, "observation",
        attempt=args.attempt, criterion=args.criterion, competency=competency, method=args.method,
        result=args.result, evidence=args.evidence, excerpt=args.excerpt, note=args.note,
        misconception=args.misconception, rater=args.rater,
    )
    print(ev["id"])
    if competency is None:
        print("uwaga: metoda nieznana — obserwacja dotyczy zadania, nie konkretnej kompetencji", file=sys.stderr)
    return 0


def cmd_revise(args) -> int:
    cat, events = _catalog(args), _events(args)
    orig = _find(events, args.observation)
    if orig is None or orig.get("type") != "observation":
        raise CliError(f"nie ma obserwacji {args.observation!r}")
    fields: dict[str, Any] = dict(
        revises=args.observation, reason=args.reason, rater=args.rater, result=args.result,
        excerpt=args.excerpt, note=args.note, misconception=args.misconception,
    )
    if args.method is not None:
        att = _find(events, orig["attempt"]) or {}
        crit = cat.criterion(att.get("task"), orig["criterion"]) or {}
        fields.update(method=args.method, competency=criterion_competency(crit, args.method))
    ev = _append(args, cat, events, "observation_revision", **fields)
    print(ev["id"])
    return 0


def cmd_recommend(args) -> int:
    cat, events = _catalog(args), _events(args)
    refs = [r.strip() for r in args.refs.split(",") if r.strip()]
    ev = _append(
        args, cat, events, "recommendation",
        competency=args.competency, task=args.task, rationale=args.rationale, refs=refs,
        hypotheses=args.hypothesis or None, decides=args.decides,
    )
    print(ev["id"])
    return 0


def cmd_status(args) -> int:
    cat, events = _catalog(args), _events(args)
    obs = derive.observations(events)
    by_comp = derive.obs_by_competency(obs)
    if args.competency:
        if cat.get(args.competency, "competency") is None:
            raise CliError(f"nie ma kompetencji {args.competency!r}")
        ids = [args.competency]
    else:
        ids = [k["id"] for k in cat.of_kind("competency") if args.all or k["id"] in by_comp]
    if not ids:
        print("Brak obserwacji. Użyj --all, żeby zobaczyć wszystkie kompetencje.")
    for i, cid in enumerate(ids):
        if i:
            print()
        _print_competency(cat, cid, by_comp)

    unknown = [o for o in obs if not o.get("competency")]
    if unknown and not args.competency:
        print("\nObserwacje bez przypisanej kompetencji (metoda nieznana):")
        for o in unknown:
            print(_describe_obs(cat, o))
    return 0


def _print_competency(cat: Catalog, cid: str, by_comp: dict[str, list[dict[str, Any]]]) -> None:
    comp = cat.get(cid, "competency")
    obs = by_comp.get(cid, [])
    state = derive.competency_state(obs)
    print(f"== {cid} [{derive.STATES[state]}]")
    print(f"   {_one_line(comp['action'])}")
    print(f"   pojęcia: {', '.join(comp.get('concepts') or [])}")
    for o in obs:
        print(_describe_obs(cat, o, indent="   "))
    untested = derive.untested_criteria(cat, cid, obs)
    if untested:
        print("   niesprawdzone kryteria: " + ", ".join(f"{t}/{c}" for t, c in untested))
    if state == "difficulty":
        states = {k: derive.competency_state(v) for k, v in by_comp.items()}
        for r in derive.prerequisites(cat, cid):
            st = derive.STATES[states.get(r["target"], "untested")]
            print(f"   kandydat do diagnozy (podstawa): {r['target']} [{st}]")
        for m in derive.misconceptions_for(cat, cid):
            print(f"   typowy błąd do wykluczenia: {m['id']} — {_one_line(m['name'])}")


def cmd_next(args) -> int:
    cat, events = _catalog(args), _events(args)
    rec, started = derive.latest_recommendation(events)
    if rec is None:
        print("Brak rekomendacji w dzienniku.")
        return 0
    obs = {o["id"]: o for o in derive.observations(events)}
    task = cat.get(rec["task"], "task") or {}
    comp = cat.get(rec["competency"], "competency") or {}
    print(f"Rekomendacja {rec['id']} ({rec['ts']})")
    if started:
        print(f"Status: rozpoczęta — próba {started}")
    else:
        print("Status: otwarta")
    print(f"Zadanie: {rec['task']} — {task.get('title', '?')}")
    print(f"Kompetencja: {rec['competency']} — {_one_line(comp.get('action'))}")
    print(f"Uzasadnienie: {rec['rationale']}")
    for h in rec.get("hypotheses") or []:
        print(f"Hipoteza: {h}")
    if rec.get("decides"):
        print(f"Co rozstrzygnie: {rec['decides']}")
    print("Przesłanki:")
    for ref in rec["refs"]:
        o = obs.get(ref)
        print(_describe_obs(cat, o, indent="   ") if o else f"   {ref} (brak obserwacji)")
    if task.get("prompt"):
        print("Polecenie:")
        print("   " + task["prompt"].strip().replace("\n", "\n   "))
    return 0


def cmd_graph(args) -> int:
    cat, events = _catalog(args), _events(args)
    print(derive.mermaid_graph(cat, derive.observations(events), with_competencies=not args.concepts_only))
    return 0


if __name__ == "__main__":
    sys.exit(main())
