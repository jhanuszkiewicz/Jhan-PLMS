#!/bin/bash
# Zapisz obraz ze schowka macOS jako zdjęcie rozwiązania: <folder tematu>/rozwiazania/<nazwa>.
#
#   bash wklej-zdjecie.sh ~/edu/analiza/05_pochodne z2.jpg
#
# Po co: zdjęcie z iPhone'a wklejone przez uniwersalny schowek trafia do
# ~/Library/Group Containers/group.com.apple.coreservices.useractivityd/shared-pasteboard/,
# którego macOS nie pozwala czytać terminalowi (EPERM). Obraz wciąż jest w schowku,
# a ten da się odczytać przez osascript. Wynik: JPEG, dłuższy bok maks. 2048 px.
set -u
temat=${1:?użycie: wklej-zdjecie.sh <folder tematu> <nazwa, np. z2.jpg>}
nazwa=${2:?użycie: wklej-zdjecie.sh <folder tematu> <nazwa, np. z2.jpg>}
[ -d "$temat" ] || { echo "błąd: nie ma folderu $temat" >&2; exit 1; }
mkdir -p "$temat/rozwiazania"
out="$temat/rozwiazania/$nazwa"
[ -e "$out" ] && { echo "błąd: $out już istnieje; wybierz inną nazwę (np. z2_2.jpg)" >&2; exit 1; }

tmp=$(mktemp -t schowek) || exit 1
trap 'rm -f "$tmp"' EXIT
for cls in JPEG PNGf TIFF; do
  : >"$tmp"
  osascript \
    -e "set d to the clipboard as «class $cls»" \
    -e "set f to open for access (POSIX file \"$tmp\") with write permission" \
    -e "set eof f to 0" -e "write d to f" -e "close access f" >/dev/null 2>&1
  [ -s "$tmp" ] && break
done
[ -s "$tmp" ] || { echo "błąd: w schowku nie ma obrazu (skopiuj zdjęcie jeszcze raz)" >&2; exit 1; }

sips -s format jpeg -Z 2048 "$tmp" --out "$out" >/dev/null || { echo "błąd: nie udało się zapisać $out" >&2; exit 1; }
echo "rozwiazania/$nazwa"
