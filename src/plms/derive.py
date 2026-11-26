"""Views computed from the catalog and the event log. Nothing here is stored."""

from __future__ import annotations

from typing import Any

from .catalog import Catalog, criterion_competencies
from .events import REVISABLE

# Provisional competency states. Mastery thresholds are to be set on pilot data
# (docs/ONTOLOGY.md); until then the state reflects only the latest attempt
# with independent evidence.
STATES = {
    "confirmed": "potwierdzona samodzielnie",
    "with_help": "tylko z pomocą",
    "difficulty": "trudność",
    "untested": "niesprawdzona",
}


def observations(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Observations merged with their revisions, plus hint context.

    `assisted` is derived from event order: an observation is assisted when a
    hint in the same attempt precedes the response it is based on.
    """
    attempts: dict[str, dict[str, Any]] = {}
    hints: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    responses: dict[str, tuple[int, dict[str, Any]]] = {}
    views: dict[str, dict[str, Any]] = {}

    for i, ev in enumerate(events):
        t = ev.get("type")
        if t == "attempt_start":
            attempts[ev["id"]] = ev
        elif t == "hint":
            hints.setdefault(ev["attempt"], []).append((i, ev))
        elif t == "response":
            responses[ev["id"]] = (i, ev)
        elif t == "observation":
            att = attempts.get(ev["attempt"], {})
            resp_i, resp = responses.get(ev["evidence"], (None, {}))
            before = [h for hi, h in hints.get(ev["attempt"], []) if resp_i is not None and hi < resp_i]
            view = dict(ev)
            view.update(
                task=att.get("task"),
                task_rev=att.get("task_rev"),
                assisted=bool(before),
                hints=before,
                evidence_text=resp.get("text"),
                revisions=[],
            )
            views[ev["id"]] = view
        elif t == "observation_revision":
            view = views.get(ev.get("revises"))
            if view is not None:
                for key in REVISABLE:
                    if key in ev:
                        view[key] = ev[key]
                view["revisions"].append(ev)
    return list(views.values())


def competency_state(obs: list[dict[str, Any]]) -> str:
    if not obs:
        return "untested"
    independent = [o for o in obs if not o["assisted"]]
    if independent:
        latest_attempt = max(o["attempt"] for o in independent)
        latest = [o for o in independent if o["attempt"] == latest_attempt]
        return "confirmed" if all(o["result"] == "pass" for o in latest) else "difficulty"
    if any(o["result"] == "pass" for o in obs):
        return "with_help"
    return "difficulty"


def obs_by_competency(obs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for o in obs:
        if o.get("competency"):
            out.setdefault(o["competency"], []).append(o)
    return out


def untested_criteria(cat: Catalog, competency: str, obs: list[dict[str, Any]]) -> list[tuple[str, str]]:
    seen = {(o["task"], o["criterion"]) for o in obs}
    out = []
    for task in cat.of_kind("task"):
        for c in task.get("criteria") or []:
            if competency in criterion_competencies(c) and (task["id"], c["id"]) not in seen:
                out.append((task["id"], c["id"]))
    return out


def prerequisites(cat: Catalog, id_: str) -> list[dict[str, Any]]:
    e = cat.get(id_) or {}
    return [r for r in e.get("relations") or [] if r.get("type") == "builds_on"]


def misconceptions_for(cat: Catalog, competency: str) -> list[dict[str, Any]]:
    return [m for m in cat.of_kind("misconception") if competency in (m.get("competencies") or [])]


def latest_recommendation(events: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str | None]:
    """Latest recommendation and the id of an attempt on its task started after it."""
    rec = None
    started = None
    for ev in events:
        if ev.get("type") == "recommendation":
            rec, started = ev, None
        elif rec is not None and ev.get("type") == "attempt_start" and ev.get("task") == rec["task"]:
            started = started or ev["id"]
    return rec, started


def mermaid_graph(cat: Catalog, obs: list[dict[str, Any]], with_competencies: bool = True) -> str:
    by_comp = obs_by_competency(obs)
    lines = ["flowchart LR"]
    for c in cat.of_kind("concept"):
        lines.append(f'  {c["id"]}["{_label(c["name"])}"]')
    if with_competencies:
        for k in cat.of_kind("competency"):
            state = competency_state(by_comp.get(k["id"], []))
            lines.append(f'  {k["id"]}(["{_label(k["action"])}"]):::{state}')
            for concept in k.get("concepts") or []:
                lines.append(f"  {concept} --- {k['id']}")
    kinds = {"concept"} | ({"competency"} if with_competencies else set())
    for e in cat.entities.values():
        if cat.kinds[e["id"]] not in kinds:
            continue
        for r in e.get("relations") or []:
            if r.get("type") == "builds_on":
                arrow = "==>" if r.get("strict") else "-->"
            else:
                arrow = "-.->"
            lines.append(f"  {r['target']} {arrow} {e['id']}")
    lines += [
        "  classDef confirmed fill:#c8e6c9,stroke:#2e7d32",
        "  classDef with_help fill:#fff3c4,stroke:#f9a825",
        "  classDef difficulty fill:#ffcdd2,stroke:#c62828",
        "  classDef untested fill:#eeeeee,stroke:#9e9e9e",
    ]
    return "\n".join(lines)


def _label(text: str, limit: int = 60) -> str:
    clean = " ".join(str(text).replace("$", "").replace("\\", "").replace('"', "'").split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"
