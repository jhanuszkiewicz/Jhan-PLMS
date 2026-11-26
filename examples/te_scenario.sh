#!/usr/bin/env bash
# Synthetic T_E scenario from docs/ONTOLOGY.md ("Scenariusz pierwszej wersji"),
# recorded the way the tutor records a real attempt.
#
#   PLMS_DATA=/tmp/plms-demo bash examples/te_scenario.sh
#   PLMS_DATA=/tmp/plms-demo uv run plms next
#
# Requires `plms` on PATH (run inside `uv run` or the project venv).
set -euo pipefail

export PLMS_SESSION="${PLMS_SESSION:-demo-1}"

# Session 1: attempt on T_E, first answer, hint, corrected answer.
A=$(plms start te_eigenspace_b)

R1=$(plms response "$A" 'Układ $(B-2I)v=0$ to $\begin{pmatrix}1&1\\2&2\end{pmatrix}v=0$, czyli $x+y=0$. Stąd $x=y$, więc baza to $\{(1,1)^\top\}$.')
plms hint "$A" 'Podstaw swój wektor do równania $x+y=0$.' >/dev/null
R2=$(plms response "$A" 'Wychodzi $1+1=2\neq0$, więc źle. Powinno być $x=-y$: rozwiązania $\{t(1,-1)^\top \mid t\in\mathbb R\}$, baza $\{(1,-1)^\top\}$. Wymiar 1, bo rząd $B-2I$ wynosi 1.')
plms end "$A" >/dev/null

# Observations: one per criterion and fragment of the answer.
plms observe "$A" --criterion E1 --evidence "$R1" --result pass \
  --excerpt '$x+y=0$' >/dev/null
O2=$(plms observe "$A" --criterion E2 --evidence "$R1" --result fail \
  --excerpt '$x=y$, baza $\{(1,1)^\top\}$' \
  --misconception sign_flip_reading_solution \
  --note 'Baza błędna mimo poprawnie zapisanego równania.')
O3=$(plms observe "$A" --criterion E2 --evidence "$R2" --result pass \
  --excerpt '$x=-y$, baza $\{(1,-1)^\top\}$, uzasadnienie wymiaru')

# Next step, with the observations it rests on.
plms recommend --competency eigenspace_basis_2x2 --task tc_eigenspace_c \
  --refs "$O2,$O3" \
  --rationale 'Równanie zapisał samodzielnie; bazę poprawił dopiero po wskazówce. Nowa próba bez podpowiedzi sprawdzi, czy sam poprawnie rozwiązuje taki układ.' \
  --hypothesis 'Trudność z odczytem rozwiązania układu jednorodnego (znak przy $x=-y$).' \
  --hypothesis 'Pojedyncza pomyłka.' \
  --decides 'Samodzielnie poprawna baza w C2 osłabia hipotezę trudności; ponowny błąd znaku ją wzmacnia.' >/dev/null
