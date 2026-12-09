#!/bin/bash
# Hook PostToolUse dla sesji w ~/edu: gdy tutor zapisał próbę/wniosek (postep.py proba|wniosek)
# albo zmienił postep.yaml, odśwież dashboard lokalny (~/edu/dashboard.html) i online
# (Cloudflare Pages, tools/dashboard/publish.py). Działa w tle i nic nie wypisuje, więc nie
# zatrzymuje rozmowy i nie zużywa kontekstu. Kilka zapisów pod rząd daje jedną publikację.
# Log: ~/.cache/plms-dashboard/odswiez.log
#
# Gdzie jest generator: $PLMS_DASH_DIR, inaczej pierwszy z ~/dev/plms-dash, ~/dev/Jhan-PLMS,
# który ma tools/dashboard/publish.py.

input=$(cat)
printf '%s' "$input" | grep -Eq 'postep\.py[^"]*(proba|wniosek)|"file_path": *"[^"]*postep\.yaml"' || exit 0

STATE="${XDG_CACHE_HOME:-$HOME/.cache}/plms-dashboard"
mkdir -p "$STATE" || exit 0
touch "$STATE/pending"
# Zamek starszy niż 10 min to pozostałość po przerwanym przebiegu.
find "$STATE/lock" -maxdepth 0 -mmin +10 -exec rmdir {} \; 2>/dev/null
mkdir "$STATE/lock" 2>/dev/null || exit 0  # przebieg już trwa; podejmie `pending`

DASH="${PLMS_DASH_DIR:-}"
if [ -z "$DASH" ]; then
  for d in "$HOME/dev/plms-dash" "$HOME/dev/Jhan-PLMS"; do
    [ -f "$d/tools/dashboard/publish.py" ] && DASH="$d" && break
  done
fi

(
  trap 'rmdir "$STATE/lock" 2>/dev/null' EXIT
  # Hook nie dostaje powłoki interaktywnej: dołóż typowe miejsca uv i node (Homebrew, nvm).
  export PATH="$HOME/.local/bin:$HOME/.homebrew/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
  if ! command -v npx >/dev/null && [ -s "$HOME/.nvm/nvm.sh" ]; then . "$HOME/.nvm/nvm.sh" >/dev/null; fi
  while [ -e "$STATE/pending" ]; do
    rm -f "$STATE/pending"
    sleep 5  # zbierz kolejne zapisy z tej samej odpowiedzi
    echo "== $(date '+%F %T')"
    if [ -z "$DASH" ]; then echo "błąd: nie znaleziono tools/dashboard/publish.py"; exit 1; fi
    cd "$DASH" && uv run -q python tools/dashboard/build.py && uv run -q python tools/dashboard/publish.py
    echo "kod wyjścia: $?"
  done
) >>"$STATE/odswiez.log" 2>&1 </dev/null &
disown 2>/dev/null
exit 0
