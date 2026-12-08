"""HTML rendering of the dashboard: one self-contained static page, no external resources."""

from __future__ import annotations

import datetime as dt
import os
import re
from html import escape as esc
from pathlib import Path
from urllib.parse import quote

import model
from model import MASTERED, NEW, TO_FIX, TO_REVIEW, Task, Topic

MONTHS = [
    "stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
    "lipca", "sierpnia", "września", "października", "listopada", "grudnia",
]  # fmt: skip
WEEKDAYS = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]

STATUS_LABEL = {NEW: "nowe", TO_FIX: "do poprawy", TO_REVIEW: "do powtórki", MASTERED: "opanowane"}
RESULT_LABEL = {"ok": "dobrze", "czesciowo": "częściowo", "zle": "źle"}
HELP_LABEL = {"brak": "bez pomocy", "wskazowka": "wskazówka", "odpowiedz": "odpowiedź", "claude": "pokazane przez Claude'a"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif"}


# ------------------------------------------------------------- helpers


def plural(n: int, one: str, few: str, many: str) -> str:
    if n == 1:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def fmt_date(date: dt.date, weekday: bool = False) -> str:
    text = f"{date.day} {MONTHS[date.month - 1]} {date.year}"
    return f"{WEEKDAYS[date.weekday()]}, {text}" if weekday else text


def stars(level: int) -> str:
    return "⋆" * level


def stars_html(level: int) -> str:
    """Stars in a span so CSS can enlarge the glyph, which is tiny in most fonts."""
    return f'<span class="s">{stars(level)}</span>'


def topic_id(topic: Topic, used: set[str]) -> str:
    base = "t-" + re.sub(r"[^a-z0-9]+", "-", f"{topic.subject}-{topic.folder}".lower()).strip("-")
    name, n = base, 2
    while name in used:
        name, n = f"{base}-{n}", n + 1
    used.add(name)
    return name


def subject_title(subject: str) -> str:
    text = subject.replace("_", " ")
    return text[:1].upper() + text[1:]


class Links:
    """Builds file links relative to the output file."""

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir

    def href(self, topic: Topic, rel: str) -> str:
        target = os.path.relpath(topic.path / rel, self.out_dir)
        return quote(target.replace(os.sep, "/"))

    def exists(self, topic: Topic, rel: str) -> bool:
        return (topic.path / rel).is_file()


# ------------------------------------------------------------ fragments


def chip(task: Task, topic_anchor: str | None = None) -> str:
    label = f"{task.nr} {stars_html(task.level)}"
    cls = f"chip st-{task.status}"
    title = f"Zadanie {task.nr}, poziom {task.level}: {STATUS_LABEL[task.status]}"
    if topic_anchor:
        return f'<a class="{cls}" href="#{esc(topic_anchor)}" title="{esc(title)}">{label}</a>'
    return f'<span class="{cls}" title="{esc(title)}">{label}</span>'


def due_text(task: Task, today: dt.date) -> str:
    if task.due is None:
        return ""
    if task.overdue_days > 0:
        n = task.overdue_days
        return f"zaległość {n} {plural(n, 'dzień', 'dni', 'dni')}"
    if task.due == today:
        return "termin: dziś"
    return f"termin: {fmt_date(task.due)}"


def render_reviews(topics: list[Topic], ids: dict[tuple[str, str], str], today: dt.date) -> str:
    items = model.due_reviews(topics, today)
    if not items:
        return '<p class="empty">Nic do powtórzenia na dziś.</p>'
    rows = []
    for topic, task in items:
        last = task.last_attempt
        note = f'<span class="note">{esc(last.note)}</span>' if last and last.note else ""
        anchor = ids[(topic.subject, topic.folder)]
        rows.append(
            f'<li class="row">'
            f'{chip(task, anchor)}'
            f'<span class="where">{esc(subject_title(topic.subject))} · {esc(topic.title)}</span>'
            f'<span class="badge st-{task.status}">{STATUS_LABEL[task.status]}</span>'
            f'<span class="due">{esc(due_text(task, today))}</span>'
            f"{note}</li>"
        )
    return f'<ul class="rows">{"".join(rows)}</ul>'


def render_next(topics: list[Topic], ids: dict[tuple[str, str], str]) -> str:
    groups = model.next_tasks(topics)
    if not groups:
        return '<p class="empty">Brak nowych zadań w aktywnych tematach.</p>'
    out = []
    for topic, tasks in groups:
        anchor = ids[(topic.subject, topic.folder)]
        chips = "".join(chip(t, anchor) for t in tasks)
        out.append(
            f'<li class="row"><span class="where"><a href="#{esc(anchor)}">{esc(topic.title)}</a>'
            f' <span class="muted">{esc(subject_title(topic.subject))}</span></span>{chips}</li>'
        )
    return f'<ul class="rows">{"".join(out)}</ul>'


def render_today(topics: list[Topic], ids: dict[tuple[str, str], str], today: dt.date) -> str:
    due = len(model.due_reviews(topics, today))
    recent = model.attempts_in_last_days(topics, today)
    broken = sum(1 for t in topics if t.error)
    warn = ""
    if broken:
        warn = (
            f'<p class="warn">{broken} {plural(broken, "temat ma", "tematy mają", "tematów ma")} błąd w '
            f'<code>postep.yaml</code> — szczegóły w widoku <a href="#tematy">Tematy</a>.</p>'
        )
    return (
        '<section class="view" id="dzis" data-nav="dzis">'
        "<h2>Dziś</h2>"
        '<div class="stats">'
        f'<div class="stat"><b>{due}</b><span>{plural(due, "powtórka", "powtórki", "powtórek")} na dziś</span></div>'
        f'<div class="stat"><b>{recent}</b><span>{plural(recent, "próba", "próby", "prób")} w ostatnich 7 dniach</span></div>'
        "</div>"
        f"{warn}"
        f"<h3>Powtórki</h3>{render_reviews(topics, ids, today)}"
        f"<h3>Kolejne zadania</h3>{render_next(topics, ids)}"
        "</section>"
    )


def bar(level: int, counts: dict[str, int]) -> str:
    total = counts[MASTERED] + counts["due"] + counts[NEW]
    if total == 0:
        return f'<div class="level"><span class="stars">{stars_html(level)}</span><span class="muted">brak zadań</span></div>'
    label = f"{counts[MASTERED]} opanowane, {counts['due']} do powtórki lub poprawy, {counts[NEW]} nowe"
    segs = "".join(
        f'<span class="seg st-{cls}" style="width:{counts[key] * 100 / total:.2f}%"></span>'
        for key, cls in ((MASTERED, MASTERED), ("due", TO_REVIEW), (NEW, NEW))
        if counts[key]
    )
    return (
        f'<div class="level"><span class="stars">{stars_html(level)}</span>'
        f'<div class="bar" role="img" aria-label="{esc(label)}">{segs}</div>'
        f'<span class="nums" title="{esc(label)}">{counts[MASTERED]} / {counts["due"]} / {counts[NEW]}</span></div>'
    )


def file_links(topic: Topic, links: Links) -> str:
    parts = []
    for label, rel in (("Wykład", topic.lecture), ("Zadania", topic.exercises)):
        if not rel:
            continue
        if links.exists(topic, rel):
            parts.append(f'<a href="{links.href(topic, rel)}">{label} (PDF)</a>')
        else:
            parts.append(f'<span class="muted" title="{esc(rel)}">{label}: brak pliku</span>')
    return " ".join(parts)


def render_topic_card(topic: Topic, anchor: str, links: Links) -> str:
    if topic.error:
        return (
            '<article class="card error">'
            f"<h4>{esc(topic.folder)}</h4>"
            f'<p>Błąd w <code>postep.yaml</code>: {esc(topic.error)}</p>'
            f'<p class="muted path">{esc(topic.subject)}/{esc(topic.folder)}/postep.yaml</p></article>'
        )
    counts = model.counts_by_level(topic)
    last = topic.last_attempt_date
    last_text = f"ostatnia próba: {fmt_date(last)}" if last else "brak prób"
    bars = "".join(bar(level, counts[level]) for level in model.LEVELS)
    return (
        '<article class="card">'
        f'<h4><a href="#{esc(anchor)}">{esc(topic.title)}</a></h4>'
        f'<p class="links">{file_links(topic, links)}</p>'
        f'<div class="levels">{bars}</div>'
        '<p class="muted small">opanowane / do powtórki lub poprawy / nowe</p>'
        f'<p class="muted small">{esc(last_text)}</p>'
        "</article>"
    )


def render_topics(topics: list[Topic], ids: dict[tuple[str, str], str], links: Links) -> str:
    if not topics:
        return (
            '<section class="view" id="tematy" data-nav="tematy"><h2>Tematy</h2>'
            '<p class="empty">Nie znaleziono żadnych plików <code>postep.yaml</code>.</p></section>'
        )
    out = ['<section class="view" id="tematy" data-nav="tematy"><h2>Tematy</h2>']
    subject = None
    for topic in topics:
        if topic.subject != subject:
            if subject is not None:
                out.append("</div>")
            subject = topic.subject
            out.append(f"<h3>{esc(subject_title(subject))}</h3>")
            out.append('<div class="cards">')
        out.append(render_topic_card(topic, ids[(topic.subject, topic.folder)], links))
    out.append("</div></section>")
    return "".join(out)


def render_attempt(topic: Topic, attempt: model.Attempt, links: Links) -> str:
    photo = ""
    if attempt.photo:
        if links.exists(topic, attempt.photo):
            href = links.href(topic, attempt.photo)
            if Path(attempt.photo).suffix.lower() in IMAGE_EXTENSIONS:
                photo = f'<a href="{href}"><img class="thumb" src="{href}" alt="zdjęcie rozwiązania" loading="lazy"></a>'
            else:
                photo = f'<a href="{href}">plik</a>'
        else:
            photo = f'<span class="muted" title="{esc(attempt.photo)}">brak pliku</span>'
    cls = "ok" if attempt.success else "fail"
    return (
        f'<tr class="{cls}"><td>{fmt_date(attempt.date)}</td>'
        f"<td>{RESULT_LABEL[attempt.result]}</td>"
        f"<td>{HELP_LABEL[attempt.help]}</td>"
        f'<td class="remark">{esc(attempt.note or "")}</td>'
        f"<td>{photo}</td></tr>"
    )


def render_task(topic: Topic, task: Task, links: Links, today: dt.date) -> str:
    summary = f'<summary class="chip st-{task.status}" title="{esc(STATUS_LABEL[task.status])}">{task.nr} {stars_html(task.level)}</summary>'
    status_line = f'<p><span class="badge st-{task.status}">{STATUS_LABEL[task.status]}</span> {esc(due_text(task, today))}</p>'
    if task.attempts:
        rows = "".join(render_attempt(topic, a, links) for a in task.attempts)
        history = (
            '<div class="scroll"><table><thead><tr><th>Data</th><th>Wynik</th><th>Pomoc</th><th>Uwaga</th><th>Zdjęcie</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div>"
        )
    else:
        history = '<p class="muted">Brak prób.</p>'
    return (
        f'<details class="task">{summary}'
        f'<div class="body"><h5>Zadanie {task.nr} · poziom {task.level} {stars_html(task.level)}</h5>{status_line}{history}</div></details>'
    )


def render_topic_view(topic: Topic, anchor: str, links: Links, today: dt.date) -> str:
    by_section: dict[int | None, list[Task]] = {}
    for task in sorted(topic.tasks, key=lambda t: t.nr):
        by_section.setdefault(task.section, []).append(task)
    out = [
        f'<section class="view" id="{esc(anchor)}" data-nav="tematy">',
        '<p class="back"><a href="#tematy">← Tematy</a></p>',
        f"<h2>{esc(topic.title)}</h2>",
        f'<p class="muted">{esc(subject_title(topic.subject))}</p>',
        f'<p class="links">{file_links(topic, links)}</p>',
        '<p class="legend">'
        + "".join(f'<span class="badge st-{s}">{STATUS_LABEL[s]}</span>' for s in model.STATUSES)
        + "</p>",
    ]
    sections = sorted(by_section, key=lambda k: (k is None, k if k is not None else 0))
    for key in sections:
        if key is None:
            name = "Pozostałe"
        else:
            name = f"{key}. {topic.sections[key]}" if key in topic.sections else f"Dział {key}"
        tiles = "".join(render_task(topic, t, links, today) for t in by_section[key])
        out.append(f"<h3>{esc(name)}</h3><div class=\"grid\">{tiles}</div>")
    if not topic.tasks:
        out.append('<p class="empty">Ten temat nie ma jeszcze zadań.</p>')
    out.append("</section>")
    return "".join(out)


# ----------------------------------------------------------------- page

CSS = """
:root{--bg:#f6f5f1;--fg:#1d1d1b;--muted:#6b6a65;--card:#fff;--line:#dcdad2;--accent:#2d5fa8;
--new:#e4e2da;--new-fg:#4a4944;--fix:#f3c6c0;--fix-fg:#7a1d12;--rev:#f6dd9a;--rev-fg:#6b4a00;--mast:#bfe3c4;--mast-fg:#1d5a2a;
--err:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#e8e6df;--muted:#9a988f;--card:#201f1c;--line:#37352f;--accent:#8fb4ee;
--new:#35332e;--new-fg:#cfcdc4;--fix:#5e2a24;--fix-fg:#ffc9c2;--rev:#5c4710;--rev-fg:#ffe6a6;--mast:#24472b;--mast-fg:#b9e8c0;--err:#ff8a80}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
a{color:var(--accent)}
code{font-size:.9em}
header.top{display:flex;flex-wrap:wrap;align-items:baseline;gap:.5rem 1.5rem;padding:.9rem 16px;border-bottom:1px solid var(--line);background:var(--card)}
header.top h1{font-size:1.1rem;margin:0}
header.top nav{display:flex;gap:.25rem}
header.top nav a{padding:.25rem .8rem;border-radius:999px;text-decoration:none;color:var(--fg)}
header.top nav a.active{background:var(--accent);color:var(--bg)}
header.top .date{margin-left:auto;color:var(--muted);font-size:.9rem}
main{max-width:64rem;margin:0 auto;padding:0 16px 3rem}
h2{font-size:1.5rem;margin:1.5rem 0 .75rem}
h3{font-size:1.1rem;margin:1.75rem 0 .5rem}
h4{margin:0 0 .25rem;font-size:1rem}
h5{margin:0 0 .4rem;font-size:.95rem}
.s{font-size:1.3em;line-height:1;vertical-align:-.1em;letter-spacing:.05em}
.muted{color:var(--muted)}.small{font-size:.85rem;margin:.15rem 0}
.view{display:none}.view.shown{display:block}
.no-js .view{display:block;border-bottom:2px solid var(--line);padding-bottom:1rem}
.stats{display:flex;flex-wrap:wrap;gap:.75rem}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.6rem 1rem;display:flex;align-items:baseline;gap:.6rem}
.stat b{font-size:1.8rem}
.warn{color:var(--err)}
.empty{color:var(--muted);font-style:italic}
.rows{list-style:none;margin:0;padding:0;background:var(--card);border:1px solid var(--line);border-radius:10px}
.row{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .75rem;padding:.55rem .8rem;border-top:1px solid var(--line)}
.row:first-child{border-top:0}
.row .where{flex:1 1 12rem}
.row .due{color:var(--muted);font-size:.85rem}
.row .note{flex-basis:100%;color:var(--muted);font-size:.85rem;font-style:italic}
.chip{display:inline-block;padding:.15rem .55rem;border-radius:8px;font-weight:600;font-size:.9rem;text-decoration:none;white-space:nowrap;border:1px solid transparent;cursor:pointer}
span.chip,a.chip{cursor:default}a.chip{cursor:pointer}
.badge{display:inline-block;padding:.05rem .5rem;border-radius:999px;font-size:.78rem;font-weight:600;margin-right:.3rem}
.st-nowe{background:var(--new);color:var(--new-fg)}
.st-do_poprawy{background:var(--fix);color:var(--fix-fg)}
.st-do_powtorki{background:var(--rev);color:var(--rev-fg)}
.st-opanowane{background:var(--mast);color:var(--mast-fg)}
.legend{margin:.5rem 0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(19rem,1fr));gap:.75rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.8rem 1rem}
.card.error{border-color:var(--err)}
.card.error p{margin:.25rem 0;color:var(--err)}.card .path{word-break:break-all;color:var(--muted)!important;font-size:.8rem}
.links{margin:.2rem 0 .6rem;display:flex;flex-wrap:wrap;gap:.25rem 1rem}
.level{display:flex;align-items:center;gap:.5rem;margin:.3rem 0}
.stars{width:2.2rem;color:var(--muted)}
.bar{flex:1;display:flex;height:.8rem;border-radius:999px;overflow:hidden;background:var(--new)}
.seg{display:block;height:100%}
.nums{font-variant-numeric:tabular-nums;font-size:.85rem;min-width:4.5rem;text-align:right}
.back{margin:1rem 0 0}
.grid{display:flex;flex-wrap:wrap;gap:.4rem}
details.task{display:inline-block}
details.task[open]{flex:1 0 100%;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.4rem .6rem .6rem}
details.task summary{list-style:none}details.task summary::-webkit-details-marker{display:none}
details.task[open] summary{margin-bottom:.4rem}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.88rem}
th,td{text-align:left;padding:.3rem .5rem;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600}
td.remark{min-width:10rem}
.thumb{max-height:3.5rem;max-width:5rem;border-radius:4px;border:1px solid var(--line);display:block}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (max-width:480px){h2{font-size:1.3rem}.cards{grid-template-columns:1fr}}
"""

JS = """
(function(){
  var views=[].slice.call(document.querySelectorAll('.view'));
  var links=[].slice.call(document.querySelectorAll('header nav a'));
  function show(){
    var id=decodeURIComponent(location.hash.slice(1))||'dzis';
    var cur=views.filter(function(v){return v.id===id})[0]||views[0];
    views.forEach(function(v){v.classList.toggle('shown',v===cur)});
    links.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+cur.dataset.nav)});
    window.scrollTo(0,0);
  }
  document.documentElement.classList.remove('no-js');
  window.addEventListener('hashchange',show);
  show();
})();
"""


def render_page(topics: list[Topic], today: dt.date, out_path: Path) -> str:
    links = Links(out_path.resolve().parent)
    used: set[str] = {"dzis", "tematy"}
    ids = {(t.subject, t.folder): topic_id(t, used) for t in topics}
    body = [
        render_today(topics, ids, today),
        render_topics(topics, ids, links),
        *(render_topic_view(t, ids[(t.subject, t.folder)], links, today) for t in topics if not t.error),
    ]
    return (
        "<!DOCTYPE html>\n"
        '<html lang="pl" class="no-js"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        "<title>Nauka — postępy</title>"
        f"<style>{CSS}</style></head><body>"
        '<header class="top"><h1>Nauka</h1><nav><a href="#dzis">Dziś</a><a href="#tematy">Tematy</a></nav>'
        f'<span class="date">{esc(fmt_date(today, weekday=True))}</span></header>'
        f'<main>{"".join(body)}</main>'
        f"<script>{JS}</script></body></html>\n"
    )
