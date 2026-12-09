"""Data model of the learning dashboard: load postep.yaml files, derive task status and review dates.

Pure functions only; `today` is always a parameter. State is derived from attempts and never stored.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Review ladder in days: after k consecutive successes the next review is ladder[min(k, 5) - 1] days later.
LADDER = (1, 3, 7, 14, 30)
RETRY_DAYS = 1

RESULTS = ("ok", "czesciowo", "zle")
HELPS = ("brak", "wskazowka", "odpowiedz", "claude")
LEVELS = (1, 2, 3)

NEW = "nowe"
TO_FIX = "do_poprawy"
TO_REVIEW = "do_powtorki"
MASTERED = "opanowane"
STATUSES = (NEW, TO_FIX, TO_REVIEW, MASTERED)

NEXT_TASKS_PER_TOPIC = 3


class TopicError(ValueError):
    """A postep.yaml that cannot be used; the message is shown to the user."""


@dataclass(frozen=True)
class Attempt:
    date: dt.date
    result: str  # ok | czesciowo | zle
    help: str  # brak | wskazowka | odpowiedz | claude
    photo: str | None = None
    note: str | None = None

    @property
    def success(self) -> bool:
        return self.result == "ok" and self.help == "brak"


@dataclass(frozen=True)
class Task:
    nr: int
    level: int
    section: int | None
    attempts: tuple[Attempt, ...]  # sorted by date (stable)
    status: str
    due: dt.date | None  # review date; None for new tasks
    overdue_days: int  # days past the due date; 0 when not overdue

    @property
    def last_attempt(self) -> Attempt | None:
        return self.attempts[-1] if self.attempts else None

    @property
    def due_now(self) -> bool:
        return self.status in (TO_FIX, TO_REVIEW)


@dataclass(frozen=True)
class Topic:
    subject: str  # folder name of the subject, e.g. "analiza"
    folder: str  # folder name of the topic, e.g. "01_zbieznosc"
    path: Path  # topic directory
    title: str
    created: dt.date | None = None
    lecture: str | None = None
    exercises: str | None = None
    sections: dict[int, str] = field(default_factory=dict)
    tasks: tuple[Task, ...] = ()
    error: str | None = None

    @property
    def last_attempt_date(self) -> dt.date | None:
        dates = [t.attempts[-1].date for t in self.tasks if t.attempts]
        return max(dates) if dates else None

    @property
    def has_attempts(self) -> bool:
        return any(t.attempts for t in self.tasks)


def parse_date(value: Any, what: str) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        try:
            return dt.date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise TopicError(f"{what}: niepoprawna data {value!r} (oczekiwano RRRR-MM-DD)")


def _opt_str(value: Any, what: str) -> str | None:
    if value is None:
        return None
    if isinstance(value, (str, int, float)):
        text = str(value).strip()
        return text or None
    raise TopicError(f"{what}: oczekiwano tekstu, jest {type(value).__name__}")


def _parse_attempt(raw: Any, where: str) -> Attempt:
    if not isinstance(raw, dict):
        raise TopicError(f"{where}: próba musi być słownikiem")
    if "data" not in raw:
        raise TopicError(f"{where}: brak pola data")
    date = parse_date(raw["data"], f"{where}, data")
    result = raw.get("wynik")
    if result not in RESULTS:
        raise TopicError(f"{where}: wynik {result!r} nie jest jednym z {'/'.join(RESULTS)}")
    help_ = raw.get("pomoc")
    if help_ is None:
        help_ = "brak"
    if help_ not in HELPS:
        raise TopicError(f"{where}: pomoc {help_!r} nie jest jedną z {'/'.join(HELPS)}")
    return Attempt(
        date=date,
        result=result,
        help=help_,
        photo=_opt_str(raw.get("zdjecie"), f"{where}, zdjecie"),
        note=_opt_str(raw.get("uwaga"), f"{where}, uwaga"),
    )


def _as_int(value: Any, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TopicError(f"{what}: oczekiwano liczby całkowitej, jest {value!r}")
    return value


def derive_status(attempts: tuple[Attempt, ...], today: dt.date) -> tuple[str, dt.date | None, int]:
    """Return (status, due date, overdue days) for attempts sorted by date.

    Success = result ok without help. Any other attempt is a failure.
    """
    if not attempts:
        return NEW, None, 0
    last = attempts[-1]
    if not last.success:
        due = last.date + dt.timedelta(days=RETRY_DAYS)
        status = TO_FIX
    else:
        streak = 0
        for attempt in reversed(attempts):
            if not attempt.success:
                break
            streak += 1
        due = last.date + dt.timedelta(days=LADDER[min(streak, len(LADDER)) - 1])
        status = TO_REVIEW if due <= today else MASTERED
    overdue = max(0, (today - due).days)
    return status, due, overdue


def _parse_task(raw: Any, index: int, today: dt.date) -> Task:
    if not isinstance(raw, dict):
        raise TopicError(f"lista[{index}]: zadanie musi być słownikiem")
    if "nr" not in raw:
        raise TopicError(f"lista[{index}]: brak pola nr")
    nr = _as_int(raw["nr"], f"lista[{index}], nr")
    where = f"zadanie {nr}"
    level = _as_int(raw.get("poziom"), f"{where}, poziom")
    if level not in LEVELS:
        raise TopicError(f"{where}: poziom {level} poza zakresem 1-3")
    section = raw.get("dzial")
    if section is not None:
        section = _as_int(section, f"{where}, dzial")
    raw_attempts = raw.get("proby")
    if raw_attempts is None:
        raw_attempts = []
    if not isinstance(raw_attempts, list):
        raise TopicError(f"{where}: proby musi być listą")
    attempts = [_parse_attempt(a, f"{where}, próba {i + 1}") for i, a in enumerate(raw_attempts)]
    attempts.sort(key=lambda a: a.date)  # stable: file order breaks ties
    attempts_t = tuple(attempts)
    status, due, overdue = derive_status(attempts_t, today)
    return Task(nr, level, section, attempts_t, status, due, overdue)


def parse_topic(data: Any, subject: str, folder: str, path: Path, today: dt.date) -> Topic:
    """Build a Topic from parsed YAML. Raises TopicError when the content is unusable."""
    if not isinstance(data, dict):
        raise TopicError("plik nie jest słownikiem YAML")
    raw_list = data.get("lista")
    if not isinstance(raw_list, list):
        raise TopicError("brak listy zadań (pole lista)")
    title = _opt_str(data.get("temat"), "temat") or folder
    created = None
    if data.get("utworzono") is not None:
        created = parse_date(data["utworzono"], "utworzono")
    sections: dict[int, str] = {}
    raw_sections = data.get("dzialy")
    if raw_sections is not None:
        if not isinstance(raw_sections, dict):
            raise TopicError("dzialy musi być słownikiem numer: nazwa")
        for key, name in raw_sections.items():
            sections[_as_int(key, "dzialy, numer")] = _opt_str(name, f"dzialy[{key}]") or str(key)
    tasks = [_parse_task(raw, i, today) for i, raw in enumerate(raw_list)]
    seen: set[int] = set()
    for task in tasks:
        if task.nr in seen:
            raise TopicError(f"zadanie {task.nr} występuje więcej niż raz")
        seen.add(task.nr)
    return Topic(
        subject=subject,
        folder=folder,
        path=path,
        title=title,
        created=created,
        lecture=_opt_str(data.get("wyklad"), "wyklad"),
        exercises=_opt_str(data.get("zadania"), "zadania"),
        sections=sections,
        tasks=tuple(tasks),
    )


def load_topic(yaml_path: Path, today: dt.date) -> Topic:
    """Read one postep.yaml; on any problem return a Topic with `error` set instead of raising."""
    path = yaml_path.parent
    folder, subject = path.name, path.parent.name
    try:
        try:
            data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            problem = getattr(exc, "problem", None) or str(exc)
            mark = getattr(exc, "problem_mark", None)
            where = f" (wiersz {mark.line + 1})" if mark is not None else ""
            raise TopicError(f"niepoprawny YAML{where}: {problem}") from exc
        except (OSError, UnicodeDecodeError) as exc:
            raise TopicError(f"nie można odczytać pliku: {exc}") from exc
        return parse_topic(data, subject, folder, path, today)
    except TopicError as exc:
        return Topic(subject=subject, folder=folder, path=path, title=folder, error=str(exc))


def load_root(root: Path, today: dt.date) -> list[Topic]:
    """Load every `<root>/<subject>/<topic>/postep.yaml`, sorted by subject and folder name.

    Directories without postep.yaml (e.g. other materials) are ignored.
    """
    topics = []
    for yaml_path in sorted(root.glob("*/*/postep.yaml")):
        if any(part.startswith(".") for part in yaml_path.relative_to(root).parts):
            continue
        topics.append(load_topic(yaml_path, today))
    topics.sort(key=lambda t: (t.subject, t.folder))
    return topics


# ----------------------------------------------------------------- views


def counts_by_level(topic: Topic) -> dict[int, dict[str, int]]:
    """Per level: number of tasks mastered, due (to fix or review, whether or not the date came) and new."""
    result = {level: {MASTERED: 0, "due": 0, NEW: 0} for level in LEVELS}
    for task in topic.tasks:
        bucket = {MASTERED: MASTERED, NEW: NEW}.get(task.status, "due")
        result[task.level][bucket] += 1
    return result


def due_reviews(topics: list[Topic], today: dt.date) -> list[tuple[Topic, Task]]:
    """Tasks whose review date has come, largest overdue first (then topic order and task number)."""
    items = [
        (topic, task)
        for topic in topics
        if topic.error is None
        for task in topic.tasks
        if task.due_now and task.due is not None and task.due <= today
    ]
    items.sort(key=lambda it: (-it[1].overdue_days, it[0].subject, it[0].folder, it[1].nr))
    return items


def next_tasks(topics: list[Topic]) -> list[tuple[Topic, list[Task]]]:
    """Up to 3 new tasks (by level, then number) for each active topic.

    Active = any attempt so far (most recently used first), plus the newest topic(s) by `utworzono`
    (all topics sharing the newest date), which are listed last. Topics with no new tasks are left out.
    """
    ok = [t for t in topics if t.error is None]
    active = sorted((t for t in ok if t.has_attempts), key=lambda t: (t.last_attempt_date, t.subject, t.folder), reverse=True)
    dated = [t.created for t in ok if t.created is not None]
    newest = [t for t in ok if dated and t.created == max(dated) and t not in active]
    result = []
    for topic in [*active, *newest]:
        fresh = sorted((t for t in topic.tasks if t.status == NEW), key=lambda t: (t.level, t.nr))
        if fresh:
            result.append((topic, fresh[:NEXT_TASKS_PER_TOPIC]))
    return result


def attempts_in_last_days(topics: list[Topic], today: dt.date, days: int = 7) -> int:
    """Attempts dated within the last `days` days, today included."""
    start = today - dt.timedelta(days=days - 1)
    return sum(1 for t in topics for task in t.tasks for a in task.attempts if start <= a.date <= today)
