"""T_E scenario from docs/ONTOLOGY.md and the first-prototype acceptance check."""

import json
import os
import shutil
import subprocess

import pytest

from .conftest import REPO


def _record_te(plms):
    """Same steps as examples/te_scenario.sh, through the Python entry point."""
    _, a, _ = plms("start", "te_eigenspace_b")
    _, r1, _ = plms("response", a, "Równanie $x+y=0$. Stąd $x=y$, baza $\\{(1,1)^\\top\\}$.")
    _, h, _ = plms("hint", a, "Podstaw swój wektor do równania $x+y=0$.")
    _, r2, _ = plms("response", a, "Powinno być $x=-y$, baza $\\{(1,-1)^\\top\\}$.")
    plms("end", a)
    _, o1, _ = plms("observe", a, "--criterion", "E1", "--evidence", r1, "--result", "pass", "--excerpt", "$x+y=0$")
    _, o2, _ = plms(
        "observe", a, "--criterion", "E2", "--evidence", r1, "--result", "fail",
        "--excerpt", "$x=y$", "--misconception", "sign_flip_reading_solution",
    )
    _, o3, _ = plms("observe", a, "--criterion", "E2", "--evidence", r2, "--result", "pass", "--excerpt", "$x=-y$")
    _, rec, _ = plms(
        "recommend", "--competency", "eigenspace_basis_2x2", "--task", "tc_eigenspace_c",
        "--refs", f"{o2},{o3}", "--rationale", "Nowa próba bez podpowiedzi.",
        "--hypothesis", "Trudność z odczytem rozwiązania.", "--hypothesis", "Pojedyncza pomyłka.",
    )
    return dict(a=a, r1=r1, h=h, r2=r2, o1=o1, o2=o2, o3=o3, rec=rec)


def test_event_ids_are_sequential_and_log_is_valid(plms):
    ids = _record_te(plms)
    assert ids["a"] == "e00001" and ids["rec"] == "e00009"
    code, out, _ = plms("validate")
    assert code == 0, out
    events = [json.loads(line) for line in (plms.data / "events.jsonl").read_text().splitlines()]
    assert [e["type"] for e in events] == [
        "attempt_start", "response", "hint", "response", "attempt_end",
        "observation", "observation", "observation", "recommendation",
    ]
    assert events[0]["task_rev"] == 1
    assert events[5]["competency"] == "eigenspace_basis_2x2"


def test_assistance_is_derived_from_event_order(plms):
    from plms import derive
    from plms.events import load_events

    ids = _record_te(plms)
    events, _ = load_events(plms.data)
    obs = {o["id"]: o for o in derive.observations(events)}
    assert obs[ids["o1"]]["assisted"] is False
    assert obs[ids["o2"]]["assisted"] is False
    assert obs[ids["o3"]]["assisted"] is True
    assert [h["id"] for h in obs[ids["o3"]]["hints"]] == [ids["h"]]


def test_status_shows_independent_vs_assisted_and_diagnosis_candidates(plms):
    _record_te(plms)
    _, out, _ = plms("status", "eigenspace_basis_2x2")
    assert "[trudność]" in out
    assert "te_eigenspace_b/E2 ✗ samodzielnie" in out
    assert "te_eigenspace_b/E2 ✓ po wskazówce" in out
    assert "kandydat do diagnozy (podstawa): homogeneous_system_2x2" in out
    assert "typowy błąd do wykluczenia: sign_flip_reading_solution" in out
    assert "tc_eigenspace_c/C2" in out  # untested criterion


def test_acceptance_resume_reconstructs_recommendation(plms):
    """Kryterium odbioru: from the log alone, a new session sees the chosen task,
    the earlier answer fragments, the hint, and why the next attempt targets this."""
    ids = _record_te(plms)
    _, out, _ = plms("--session", "new", "next")
    assert f"Rekomendacja {ids['rec']}" in out
    assert "Status: otwarta" in out
    assert "tc_eigenspace_c" in out
    assert "Nowa próba bez podpowiedzi." in out
    assert "$x=y$" in out and "$x=-y$" in out  # error stays visible next to the correction
    assert "Podstaw swój wektor" in out
    assert "Pojedyncza pomyłka." in out
    assert "C=\\begin{pmatrix}5&2\\\\3&4\\end{pmatrix}" in out

    _, b, _ = plms("start", "tc_eigenspace_c")
    _, out, _ = plms("next")
    assert f"Status: rozpoczęta — próba {b}" in out


def test_new_independent_pass_confirms_competency(plms):
    _record_te(plms)
    _, b, _ = plms("start", "tc_eigenspace_c")
    _, r, _ = plms("response", b, "$3x+2y=0$, baza $\\{(2,-3)^\\top\\}$")
    for crit in ("C1", "C2"):
        plms("observe", b, "--criterion", crit, "--evidence", r, "--result", "pass", "--excerpt", "ok")
    _, out, _ = plms("status", "eigenspace_basis_2x2")
    assert "[potwierdzona samodzielnie]" in out


@pytest.mark.parametrize(
    "args, message",
    [
        (["observe", "e00001", "--criterion", "X9", "--evidence", "e00002", "--result", "pass", "--excerpt", "x"],
         "nie ma kryterium"),
        (["observe", "e00001", "--criterion", "E1", "--evidence", "e00001", "--result", "pass", "--excerpt", "x"],
         "is not a response in attempt"),
        (["recommend", "--competency", "eigenspace_basis_2x2", "--task", "tc_eigenspace_c",
          "--refs", "e00002", "--rationale", "x"], "is not an earlier observation"),
        (["start", "no_such_task"], "nie ma zadania"),
    ],
)
def test_invalid_events_are_rejected(plms, args, message):
    plms("start", "te_eigenspace_b")
    plms("response", "e00001", "odpowiedź")
    before = (plms.data / "events.jsonl").read_text()
    code, _, err = plms(*args)
    assert code == 1
    assert message in err
    assert (plms.data / "events.jsonl").read_text() == before


def test_no_events_after_attempt_end(plms):
    plms("start", "te_eigenspace_b")
    plms("end", "e00001")
    code, _, err = plms("response", "e00001", "za późno")
    assert code == 1 and "already ended" in err


def test_unknown_method_leaves_competency_open_until_revised(plms):
    _, a, _ = plms("start", "ta_diagonalize_symmetric")
    _, r, _ = plms("response", a, "$P=\\begin{pmatrix}1&1\\\\1&-1\\end{pmatrix}$, $D=\\operatorname{diag}(3,1)$")
    code, o, err = plms("observe", a, "--criterion", "A2", "--evidence", r, "--result", "pass", "--excerpt", "P")
    assert code == 0 and "metoda nieznana" in err
    _, out, _ = plms("status")
    assert "bez przypisanej kompetencji" in out

    code, _, _ = plms("revise", o, "--method", "guess_verify", "--reason", "Uczeń potwierdził, że odgadł kierunki.")
    assert code == 0
    _, out, _ = plms("status", "eigenvector_check")
    assert "ta_diagonalize_symmetric/A2 ✓ samodzielnie" in out
    assert "zrewidowana" in out


@pytest.mark.skipif(shutil.which("plms") is None, reason="plms not on PATH (run via `uv run pytest`)")
def test_example_script_runs(tmp_path):
    env = dict(os.environ, PLMS_DATA=str(tmp_path / "data"), PLMS_TS="2026-11-26T12:00:00+01:00")
    subprocess.run(["bash", str(REPO / "examples" / "te_scenario.sh")], check=True, env=env)
    out = subprocess.run(["plms", "next"], check=True, env=env, capture_output=True, text=True).stdout
    assert "tc_eigenspace_c" in out and "Podstaw swój wektor" in out
