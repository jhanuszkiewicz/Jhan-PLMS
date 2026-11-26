"""Catalog: concepts, competencies, tasks and misconceptions stored as YAML files.

Layout: <catalog>/<folder>/<id>.yaml, one entity per file. IDs are unique across
all kinds, so relations and references need only the ID.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

FOLDERS = {
    "concepts": "concept",
    "competencies": "competency",
    "tasks": "task",
    "misconceptions": "misconception",
}

REQUIRED = {
    "concept": ["id", "rev", "name", "definition", "modules"],
    "competency": ["id", "rev", "concepts", "action", "scope", "success_criterion"],
    "task": ["id", "rev", "title", "prompt", "criteria", "methods"],
    "misconception": ["id", "rev", "name", "description", "competencies"],
}

# Relations are stored on the dependent node and point to the earlier node:
#   builds_on  — target is a didactic basis for this node (strict = hard requirement)
#   helped_by  — target helps but other paths stay open
RELATION_TYPES = {"builds_on", "helped_by"}
RELATION_KINDS = {"concept", "competency"}


@dataclass
class Catalog:
    entities: dict[str, dict[str, Any]] = field(default_factory=dict)
    kinds: dict[str, str] = field(default_factory=dict)
    paths: dict[str, Path] = field(default_factory=dict)

    def get(self, id_: str, kind: str | None = None) -> dict[str, Any] | None:
        if id_ not in self.entities:
            return None
        if kind is not None and self.kinds[id_] != kind:
            return None
        return self.entities[id_]

    def of_kind(self, kind: str) -> list[dict[str, Any]]:
        return [e for i, e in self.entities.items() if self.kinds[i] == kind]

    def criterion(self, task_id: str, criterion_id: str) -> dict[str, Any] | None:
        task = self.get(task_id, "task")
        if task is None:
            return None
        for c in task.get("criteria") or []:
            if c.get("id") == criterion_id:
                return c
        return None

    def method_ids(self, task_id: str) -> list[str]:
        task = self.get(task_id, "task") or {}
        return [m.get("id") for m in task.get("methods") or []]


def criterion_competency(criterion: dict[str, Any], method: str | None) -> str | None:
    """Competency a criterion provides evidence for.

    A criterion either maps to one competency, or its mapping depends on the
    solution method. With an unknown method the result is None: the observation
    supports the task, and the method stays a hypothesis.
    """
    if "competency" in criterion:
        return criterion["competency"]
    if method is None:
        return None
    return (criterion.get("by_method") or {}).get(method)


def criterion_competencies(criterion: dict[str, Any]) -> set[str]:
    if "competency" in criterion:
        return {criterion["competency"]} if criterion["competency"] else set()
    return {c for c in (criterion.get("by_method") or {}).values() if c}


def load_catalog(root: Path) -> tuple[Catalog, list[str]]:
    cat = Catalog()
    errors: list[str] = []
    if not root.is_dir():
        return cat, [f"catalog directory not found: {root}"]
    for folder, kind in FOLDERS.items():
        d = root / folder
        if not d.is_dir():
            continue
        for path in sorted(d.glob("*.yaml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
            except yaml.YAMLError as exc:
                errors.append(f"{path}: invalid YAML: {exc}")
                continue
            if not isinstance(data, dict):
                errors.append(f"{path}: expected a mapping")
                continue
            id_ = data.get("id")
            if id_ != path.stem:
                errors.append(f"{path}: id {id_!r} must match file name {path.stem!r}")
                continue
            if id_ in cat.entities:
                errors.append(f"{path}: duplicate id {id_!r} (also {cat.paths[id_]})")
                continue
            cat.entities[id_] = data
            cat.kinds[id_] = kind
            cat.paths[id_] = path
    return cat, errors


def _ref(cat: Catalog, id_: Any, kind: str, where: str, errors: list[str]) -> None:
    if cat.get(id_, kind) is None:
        errors.append(f"{where}: unknown {kind} {id_!r}")


def validate_catalog(cat: Catalog) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    for id_, e in cat.entities.items():
        kind = cat.kinds[id_]
        where = f"{kind} {id_}"
        for key in REQUIRED[kind]:
            if key not in e:
                errors.append(f"{where}: missing field {key!r}")
        rev = e.get("rev")
        if not isinstance(rev, int) or rev < 1:
            errors.append(f"{where}: rev must be a positive integer")

        for i, rel in enumerate(e.get("relations") or []):
            rw = f"{where} relation #{i + 1}"
            if kind not in RELATION_KINDS:
                errors.append(f"{rw}: relations are allowed only on concepts and competencies")
                continue
            rtype = rel.get("type")
            if rtype not in RELATION_TYPES:
                errors.append(f"{rw}: unknown type {rtype!r}")
            target = rel.get("target")
            if target not in cat.entities:
                errors.append(f"{rw}: unknown target {target!r}")
            elif cat.kinds[target] != kind:
                errors.append(f"{rw}: target {target!r} is a {cat.kinds[target]}, expected {kind}")
            elif target == id_:
                errors.append(f"{rw}: relation to itself")
            if not rel.get("rationale"):
                errors.append(f"{rw}: missing rationale")
            if not rel.get("source"):
                errors.append(f"{rw}: missing source")
            if rtype == "builds_on" and not isinstance(rel.get("strict", False), bool):
                errors.append(f"{rw}: strict must be true or false")
            if rtype == "helped_by" and "strict" in rel:
                errors.append(f"{rw}: strict applies only to builds_on")

        if kind == "competency":
            for c in e.get("concepts") or []:
                _ref(cat, c, "concept", where, errors)
        elif kind == "misconception":
            for c in e.get("competencies") or []:
                _ref(cat, c, "competency", where, errors)
        elif kind == "task":
            _validate_task(cat, id_, e, errors)

    _check_cycles(cat, errors, warnings)
    return errors, warnings


def _validate_task(cat: Catalog, id_: str, task: dict[str, Any], errors: list[str]) -> None:
    where = f"task {id_}"
    target = task.get("diagnostic_target")
    if target is not None:
        _ref(cat, target, "competency", f"{where} diagnostic_target", errors)

    methods = task.get("methods") or []
    if not methods:
        errors.append(f"{where}: at least one method is required")
    method_ids = [m.get("id") for m in methods]
    if len(set(method_ids)) != len(method_ids):
        errors.append(f"{where}: duplicate method ids")
    requires = {}
    for m in methods:
        mw = f"{where} method {m.get('id')}"
        if not m.get("requires"):
            errors.append(f"{mw}: missing requires")
        for c in m.get("requires") or []:
            _ref(cat, c, "competency", mw, errors)
        requires[m.get("id")] = set(m.get("requires") or [])

    criteria = task.get("criteria") or []
    if not criteria:
        errors.append(f"{where}: at least one criterion is required")
    crit_ids = [c.get("id") for c in criteria]
    if len(set(crit_ids)) != len(crit_ids):
        errors.append(f"{where}: duplicate criterion ids")
    for c in criteria:
        cw = f"{where} criterion {c.get('id')}"
        if not c.get("description"):
            errors.append(f"{cw}: missing description")
        has_fixed = "competency" in c
        has_by_method = "by_method" in c
        if has_fixed == has_by_method:
            errors.append(f"{cw}: needs exactly one of competency / by_method")
            continue
        if has_fixed:
            _ref(cat, c["competency"], "competency", cw, errors)
            for mid, req in requires.items():
                if c["competency"] not in req:
                    errors.append(f"{cw}: competency {c['competency']!r} missing from requires of method {mid!r}")
        else:
            by_method = c["by_method"] or {}
            for mid in method_ids:
                if mid not in by_method:
                    errors.append(f"{cw}: no mapping for method {mid!r}")
            for mid, comp in by_method.items():
                if mid not in requires:
                    errors.append(f"{cw}: unknown method {mid!r}")
                    continue
                _ref(cat, comp, "competency", cw, errors)
                if comp not in requires[mid]:
                    errors.append(f"{cw}: competency {comp!r} missing from requires of method {mid!r}")


def _check_cycles(cat: Catalog, errors: list[str], warnings: list[str]) -> None:
    for strict_only in (True, False):
        graph: dict[str, list[str]] = {}
        for id_, e in cat.entities.items():
            for rel in e.get("relations") or []:
                if rel.get("type") != "builds_on" or rel.get("target") not in cat.entities:
                    continue
                if strict_only and not rel.get("strict", False):
                    continue
                graph.setdefault(id_, []).append(rel["target"])
        cycle = _find_cycle(graph)
        if cycle:
            msg = "builds_on cycle: " + " -> ".join(cycle)
            if strict_only:
                errors.append("strict " + msg)
                return
            warnings.append(msg)


def _find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    WHITE, GREY, BLACK = 0, 1, 2
    color: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        color[node] = GREY
        stack.append(node)
        for nxt in graph.get(node, []):
            state = color.get(nxt, WHITE)
            if state == GREY:
                return stack[stack.index(nxt):] + [nxt]
            if state == WHITE:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        color[node] = BLACK
        return None

    for node in list(graph):
        if color.get(node, WHITE) == WHITE:
            found = visit(node)
            if found:
                return found
    return None
