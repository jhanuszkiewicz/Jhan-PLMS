"""Append-only event log (JSONL) of attempts, responses, hints and observations.

Every event has a global id (e00001, e00002, ...). An attempt is referred to by
the id of its attempt_start event, an observation by the id of its observation
event. Events are never edited; a new interpretation is an observation_revision
that points to the original observation.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .catalog import Catalog, criterion_competency

RESULTS = ("pass", "partial", "fail")

REQUIRED = {
    "attempt_start": ["task", "task_rev"],
    "response": ["attempt", "text"],
    "hint": ["attempt", "text"],
    "attempt_end": ["attempt"],
    "observation": ["attempt", "criterion", "result", "evidence", "excerpt", "rater"],
    "observation_revision": ["revises", "reason", "rater"],
    "recommendation": ["competency", "task", "rationale", "refs"],
}

# Fields an observation_revision may override.
REVISABLE = ("result", "method", "competency", "excerpt", "note", "misconception")


def now_ts() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def events_path(data_dir: Path) -> Path:
    return data_dir / "events.jsonl"


def load_events(data_dir: Path) -> tuple[list[dict[str, Any]], list[str]]:
    path = events_path(data_dir)
    events: list[dict[str, Any]] = []
    errors: list[str] = []
    if not path.exists():
        return events, errors
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}:{n}: invalid JSON: {exc}")
            continue
        if not isinstance(ev, dict):
            errors.append(f"{path}:{n}: expected an object")
            continue
        events.append(ev)
    return events, errors


def next_id(events: list[dict[str, Any]]) -> str:
    return f"e{len(events) + 1:05d}"


def append_event(data_dir: Path, event: dict[str, Any]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    with events_path(data_dir).open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def validate_events(cat: Catalog, events: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    by_id: dict[str, dict[str, Any]] = {}
    attempts: dict[str, dict[str, Any]] = {}
    ended: set[str] = set()

    for n, ev in enumerate(events, start=1):
        eid = ev.get("id")
        where = f"event {eid or '#' + str(n)}"
        if eid != f"e{n:05d}":
            errors.append(f"{where}: expected id e{n:05d}")
        etype = ev.get("type")
        if etype not in REQUIRED:
            errors.append(f"{where}: unknown type {etype!r}")
            continue
        if not ev.get("ts"):
            errors.append(f"{where}: missing ts")
        missing = [k for k in REQUIRED[etype] if ev.get(k) in (None, "", [])]
        if missing:
            errors.append(f"{where}: missing {', '.join(missing)}")
            by_id[eid] = ev
            continue

        if etype == "attempt_start":
            task = cat.get(ev["task"], "task")
            if task is None:
                errors.append(f"{where}: unknown task {ev['task']!r}")
            elif task.get("rev") != ev["task_rev"]:
                warnings.append(f"{where}: task {ev['task']} logged at rev {ev['task_rev']}, catalog has rev {task.get('rev')}")
            attempts[eid] = ev

        elif etype in ("response", "hint", "attempt_end"):
            att = ev["attempt"]
            if att not in attempts:
                errors.append(f"{where}: unknown attempt {att!r}")
            elif att in ended:
                errors.append(f"{where}: attempt {att} already ended")
            if etype == "attempt_end":
                ended.add(att)

        elif etype == "observation":
            _validate_observation(cat, ev, where, by_id, attempts, errors, warnings)

        elif etype == "observation_revision":
            orig = by_id.get(ev["revises"])
            if orig is None or orig.get("type") != "observation":
                errors.append(f"{where}: revises unknown observation {ev['revises']!r}")
            if "result" in ev and ev["result"] not in RESULTS:
                errors.append(f"{where}: result must be one of {', '.join(RESULTS)}")
            if not any(k in ev for k in REVISABLE):
                errors.append(f"{where}: revision changes nothing")
            if ev.get("competency") and cat.get(ev["competency"], "competency") is None:
                errors.append(f"{where}: unknown competency {ev['competency']!r}")

        elif etype == "recommendation":
            if cat.get(ev["competency"], "competency") is None:
                errors.append(f"{where}: unknown competency {ev['competency']!r}")
            if cat.get(ev["task"], "task") is None:
                errors.append(f"{where}: unknown task {ev['task']!r}")
            for ref in ev["refs"]:
                if by_id.get(ref, {}).get("type") != "observation":
                    errors.append(f"{where}: ref {ref!r} is not an earlier observation")

        by_id[eid] = ev

    return errors, warnings


def _validate_observation(cat, ev, where, by_id, attempts, errors, warnings) -> None:
    att = attempts.get(ev["attempt"])
    if att is None:
        errors.append(f"{where}: unknown attempt {ev['attempt']!r}")
        return
    if ev["result"] not in RESULTS:
        errors.append(f"{where}: result must be one of {', '.join(RESULTS)}")
    evidence = by_id.get(ev["evidence"])
    if evidence is None or evidence.get("type") != "response" or evidence.get("attempt") != ev["attempt"]:
        errors.append(f"{where}: evidence {ev['evidence']!r} is not a response in attempt {ev['attempt']}")
    if ev.get("misconception") and cat.get(ev["misconception"], "misconception") is None:
        errors.append(f"{where}: unknown misconception {ev['misconception']!r}")

    task = cat.get(att["task"], "task")
    if task is None:
        return
    method = ev.get("method")
    if method is not None and method not in cat.method_ids(att["task"]):
        errors.append(f"{where}: unknown method {method!r} for task {att['task']}")
    crit = cat.criterion(att["task"], ev["criterion"])
    if crit is None:
        errors.append(f"{where}: unknown criterion {ev['criterion']!r} for task {att['task']}")
        return
    if task.get("rev") != att.get("task_rev"):
        return  # mapping may have changed; trust the competency stored in the event
    expected = criterion_competency(crit, method)
    if ev.get("competency") != expected:
        errors.append(f"{where}: competency {ev.get('competency')!r} does not match mapping {expected!r}")
