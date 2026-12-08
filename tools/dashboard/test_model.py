import datetime as dt
from pathlib import Path

import pytest

import model
from model import MASTERED, NEW, TO_FIX, TO_REVIEW

TODAY = dt.date(2026, 12, 10)


def d(day: int) -> dt.date:
    return dt.date(2026, 12, day)


def att(day: int, result: str = "ok", help_: str = "brak") -> model.Attempt:
    return model.Attempt(date=d(day), result=result, help=help_)


def status(*attempts: model.Attempt, today: dt.date = TODAY):
    return model.derive_status(tuple(attempts), today)


# ------------------------------------------------------------ status rules


def test_no_attempts_is_new():
    assert status() == (NEW, None, 0)


@pytest.mark.parametrize(
    "result,help_",
    [("zle", "brak"), ("czesciowo", "brak"), ("ok", "wskazowka"), ("ok", "odpowiedz"), ("ok", "claude")],
)
def test_failure_means_retry_next_day(result, help_):
    st, due, overdue = status(att(8, result, help_))
    assert (st, due, overdue) == (TO_FIX, d(9), 1)


def test_failure_today_is_not_yet_due():
    st, due, overdue = status(att(10, "zle"))
    assert (st, due, overdue) == (TO_FIX, d(11), 0)


@pytest.mark.parametrize(
    "k,gap",
    [(1, 1), (2, 3), (3, 7), (4, 14), (5, 30), (6, 30), (9, 30)],
)
def test_success_streak_follows_ladder(k, gap):
    attempts = [att(1)] * k  # dates do not matter for the streak, only the last one
    attempts[-1] = att(5)
    st, due, _ = status(*attempts)
    assert due == d(5) + dt.timedelta(days=gap)


def test_mastered_when_due_in_future():
    st, due, overdue = status(att(9), today=TODAY)  # k=1 -> due 10th = today -> due now
    assert (st, due) == (TO_REVIEW, d(10))
    st, due, overdue = status(att(10), today=TODAY)  # due 11th
    assert (st, due, overdue) == (MASTERED, d(11), 0)


def test_overdue_days_counted_from_due_date():
    st, due, overdue = status(att(1), today=TODAY)  # due 2nd, today 10th
    assert (st, due, overdue) == (TO_REVIEW, d(2), 8)


def test_failure_after_successes_resets_streak():
    attempts = [att(1), att(2), att(4), att(5, "zle"), att(6), att(7)]
    st, due, _ = status(*attempts)
    # streak after the failure is 2 -> 3 day gap from the last success
    assert due == d(7) + dt.timedelta(days=3)
    assert st == TO_REVIEW  # due on the 10th = today
    assert status(*attempts, today=d(9))[0] == MASTERED


def test_last_attempt_failure_after_long_streak_is_to_fix():
    st, due, _ = status(att(1), att(2), att(5), att(7, "czesciowo"))
    assert (st, due) == (TO_FIX, d(8))


def test_success_with_help_breaks_streak():
    st, due, _ = status(att(1), att(2), att(3, "ok", "wskazowka"), att(4))
    assert due == d(4) + dt.timedelta(days=1)


# ----------------------------------------------------------- parse_topic


def parse(data, today=TODAY):
    return model.parse_topic(data, "analiza", "01_x", Path("/nope"), today)


def test_attempts_sorted_by_date_stably():
    data = {
        "lista": [
            {
                "nr": 1,
                "poziom": 1,
                "proby": [
                    {"data": d(5), "wynik": "ok", "uwaga": "late"},
                    {"data": d(2), "wynik": "zle", "uwaga": "first"},
                    {"data": d(5), "wynik": "zle", "uwaga": "same day, later in file"},
                ],
            }
        ]
    }
    task = parse(data).tasks[0]
    assert [a.note for a in task.attempts] == ["first", "late", "same day, later in file"]
    assert task.status == TO_FIX  # the last one in file order wins the tie


def test_optional_fields_may_be_missing_or_null():
    data = {
        "lista": [
            {"nr": 3, "poziom": 2, "dzial": None, "proby": [{"data": "2026-12-09", "wynik": "ok", "zdjecie": None}]},
            {"nr": 4, "poziom": 3},
        ],
    }
    topic = parse(data)
    assert topic.title == "01_x"  # falls back to the folder name
    assert topic.lecture is None and topic.exercises is None and topic.sections == {}
    first, second = topic.tasks
    assert first.attempts[0].help == "brak" and first.attempts[0].photo is None
    assert first.status == TO_REVIEW  # success on 9th, due 10th = today
    assert (second.status, second.attempts) == (NEW, ())


def test_date_may_be_string():
    topic = parse({"utworzono": "2026-12-01", "lista": [{"nr": 1, "poziom": 1, "proby": [{"data": "2026-12-02", "wynik": "ok"}]}]})
    assert topic.created == d(1) and topic.tasks[0].attempts[0].date == d(2)


@pytest.mark.parametrize(
    "data,fragment",
    [
        (None, "słownikiem"),
        ([1, 2], "słownikiem"),
        ({}, "lista"),
        ({"lista": "x"}, "lista"),
        ({"lista": [3]}, "słownikiem"),
        ({"lista": [{"poziom": 1}]}, "nr"),
        ({"lista": [{"nr": 1, "poziom": 4}]}, "poziom"),
        ({"lista": [{"nr": 1}]}, "poziom"),
        ({"lista": [{"nr": 1, "poziom": 1}, {"nr": 1, "poziom": 2}]}, "więcej niż raz"),
        ({"lista": [{"nr": 1, "poziom": 1, "proby": "x"}]}, "proby"),
        ({"lista": [{"nr": 1, "poziom": 1, "proby": [{"wynik": "ok"}]}]}, "data"),
        ({"lista": [{"nr": 1, "poziom": 1, "proby": [{"data": "wczoraj", "wynik": "ok"}]}]}, "data"),
        ({"lista": [{"nr": 1, "poziom": 1, "proby": [{"data": d(1), "wynik": "super"}]}]}, "wynik"),
        ({"lista": [{"nr": 1, "poziom": 1, "proby": [{"data": d(1), "wynik": "ok", "pomoc": "ściąga"}]}]}, "pomoc"),
        ({"lista": [], "dzialy": [1, 2]}, "dzialy"),
    ],
)
def test_bad_content_raises_topic_error(data, fragment):
    with pytest.raises(model.TopicError, match=fragment):
        parse(data)


# ------------------------------------------------------------- loading


def write(root: Path, subject: str, folder: str, text: str) -> Path:
    path = root / subject / folder / "postep.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_load_topic_reads_yaml(tmp_path):
    path = write(
        tmp_path,
        "analiza",
        "01_a",
        "temat: Temat A\nutworzono: 2026-12-05\ndzialy:\n  1: Dział\nlista:\n  - {nr: 1, poziom: 1, dzial: 1, proby: []}\n",
    )
    topic = model.load_topic(path, TODAY)
    assert topic.error is None
    assert (topic.subject, topic.folder, topic.title, topic.created) == ("analiza", "01_a", "Temat A", d(5))
    assert topic.sections == {1: "Dział"} and len(topic.tasks) == 1


def test_broken_yaml_gives_error_topic_not_exception(tmp_path):
    path = write(tmp_path, "analiza", "01_a", "temat: [niedomknięte\nlista: {\n")
    topic = model.load_topic(path, TODAY)
    assert topic.error and "YAML" in topic.error
    assert topic.tasks == () and topic.title == "01_a"


def test_missing_lista_gives_error_topic(tmp_path):
    path = write(tmp_path, "analiza", "01_a", "temat: X\n")
    assert "lista" in model.load_topic(path, TODAY).error


def test_empty_file_gives_error_topic(tmp_path):
    path = write(tmp_path, "analiza", "01_a", "")
    assert model.load_topic(path, TODAY).error


def test_non_utf8_file_gives_error_topic(tmp_path):
    path = write(tmp_path, "analiza", "01_a", "")
    path.write_bytes(b"\xff\xfe\x00bad")
    assert model.load_topic(path, TODAY).error


def test_load_root_sorts_and_ignores_other_material(tmp_path):
    ok = "temat: T\nlista: []\n"
    write(tmp_path, "b_przedmiot", "01_x", ok)
    write(tmp_path, "analiza", "02_y", ok)
    write(tmp_path, "analiza", "01_x", ok)
    (tmp_path / "algebra" / "wyklady").mkdir(parents=True)  # no postep.yaml: ignored
    (tmp_path / ".hidden" / "01_x").mkdir(parents=True)
    (tmp_path / ".hidden" / "01_x" / "postep.yaml").write_text(ok)
    (tmp_path / "dashboard.html").write_text("old")
    topics = model.load_root(tmp_path, TODAY)
    assert [(t.subject, t.folder) for t in topics] == [("analiza", "01_x"), ("analiza", "02_y"), ("b_przedmiot", "01_x")]


# --------------------------------------------------------------- views


def make_topic(folder: str, tasks: list[dict], created: str | None = "2026-12-01", subject: str = "analiza") -> model.Topic:
    data = {"temat": folder, "utworzono": created, "lista": tasks}
    return model.parse_topic(data, subject, folder, Path("/nope"), TODAY)


def task(nr, level=1, proby=None):
    return {"nr": nr, "poziom": level, "dzial": 1, "proby": proby or []}


def tries(*pairs):
    return [{"data": d(day), "wynik": res} for day, res in pairs]


def test_counts_by_level():
    topic = make_topic(
        "t",
        [
            task(1, 1, tries((9, "ok"), (10, "ok"))),  # due 13th -> mastered
            task(2, 1, tries((1, "ok"))),  # overdue -> due
            task(3, 1, tries((9, "zle"))),  # to fix -> due
            task(4, 1),
            task(5, 3),
        ],
    )
    c = model.counts_by_level(topic)
    assert c[1] == {MASTERED: 1, "due": 2, NEW: 1}
    assert c[2] == {MASTERED: 0, "due": 0, NEW: 0}
    assert c[3] == {MASTERED: 0, "due": 0, NEW: 1}


def test_due_reviews_sorted_by_overdue_and_exclude_future():
    a = make_topic("a", [task(1, 1, tries((8, "ok"))), task(2, 1, tries((9, "zle")))])  # due 9th (1 d), due 10th (0 d)
    b = make_topic("b", [task(1, 1, tries((1, "zle"))), task(2, 1, tries((10, "zle"))), task(3, 1, tries((10, "ok")))])
    items = model.due_reviews([a, b], TODAY)
    assert [(t.folder, k.nr, k.overdue_days) for t, k in items] == [("b", 1, 8), ("a", 1, 1), ("a", 2, 0)]


def test_due_reviews_skip_error_topics():
    broken = model.Topic("analiza", "x", Path("/nope"), "x", error="boom")
    assert model.due_reviews([broken], TODAY) == []


def test_next_tasks_active_topics_then_newest_topic():
    old_idle = make_topic("old", [task(1)], created="2026-12-01")
    active = make_topic("act", [task(3, 2), task(1, 3), task(2, 1, tries((9, "ok"))), task(4, 1), task(5, 1), task(6, 1)])
    newest = make_topic("new", [task(9, 1), task(8, 1)], created="2026-12-09")
    result = model.next_tasks([old_idle, active, newest])
    assert [t.folder for t, _ in result] == ["act", "new"]  # old_idle is neither active nor newest
    assert [k.nr for k in result[0][1]] == [4, 5, 6]  # three new tasks by (level, nr); task 2 already tried
    assert [k.nr for k in result[1][1]] == [8, 9]


def test_next_tasks_active_ordered_by_last_activity_and_ties_share_newest():
    a = make_topic("a", [task(1, 1, tries((3, "ok"))), task(2)], created="2026-12-01")
    b = make_topic("b", [task(1, 1, tries((8, "ok"))), task(2)], created="2026-12-02")
    c = make_topic("c", [task(1)], created="2026-12-09")
    e = make_topic("e", [task(1)], created="2026-12-09")
    result = model.next_tasks([a, b, c, e])
    assert [t.folder for t, _ in result] == ["b", "a", "c", "e"]


def test_next_tasks_skips_topic_without_new_tasks_and_error_topics():
    done = make_topic("done", [task(1, 1, tries((9, "ok")))])
    broken = model.Topic("analiza", "x", Path("/nope"), "x", error="boom")
    assert model.next_tasks([done, broken]) == []


def test_attempts_in_last_7_days():
    topic = make_topic("t", [task(1, 1, tries((3, "zle"), (4, "zle"), (10, "ok"))), task(2, 1, tries((9, "ok")))])
    # window is 4th..10th: the attempt on the 3rd is out
    assert model.attempts_in_last_days([topic], TODAY) == 3
