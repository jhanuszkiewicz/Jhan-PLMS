# Nauka w Claude Code: styl `tutor`

Claude Code domyślnie dostaje prompt agenta programistycznego: ma działać zwięźle i raportować wykonanie, a nie tłumaczyć. Dlatego rozmowa o zadaniach brzmi tam gorzej niż w Claude chat, choć to ten sam model. Styl `tutor` podmienia tę część promptu na instrukcje korepetytora i dodaje zapis tego, czego tutor dowiedział się w rozmowie, do danych PLMS.

## Co jest w repo

| Plik | Rola |
| --- | --- |
| [`.claude/output-styles/tutor.md`](../.claude/output-styles/tutor.md) | Styl rozmowy (`keep-coding-instructions: false`): intuicja przed formalizmem, krok po kroku, stopniowane podpowiedzi zamiast gotowców, jedno pytanie kontrolne; wzory w LaTeX-u w formie, którą renderuje aplikacja desktop (`\( \)` w zdaniu, `$$ $$` w bloku); zasady oszczędzania kontekstu. Plus protokół zapisu. |
| [`.claude/skills/zapisz/`](../.claude/skills/zapisz/SKILL.md) | `/zapisz` na koniec sesji: przegląd rozmowy, dopisanie brakujących prób i wniosków, podsumowanie. |
| [`tools/postep/postep.py`](../tools/postep/postep.py) | Jedyna droga zapisu do `postep.yaml`: `proba`, `wniosek`, `stan`. Zachowuje komentarze i format, waliduje numer zadania i wartości. |
| [`tools/postep/wklej-zdjecie.sh`](../tools/postep/wklej-zdjecie.sh) | Zapisuje obraz ze schowka macOS do `rozwiazania/`, gdy zdjęcie z iPhone'a przyszło przez uniwersalny schowek (ścieżka `shared-pasteboard` daje EPERM). |
| [`tools/postep/edu-settings.json`](../tools/postep/edu-settings.json) | Wzór `~/edu/.claude/settings.json`: styl `tutor` domyślnie w `~/edu` i hook `SessionStart`, który na starcie wstrzykuje `postep stan`, hook `PostToolUse` ([`odswiez-dashboard.sh`](../tools/postep/odswiez-dashboard.sh)), który po zapisie w tle przebudowuje dashboard lokalny i publikuje go online, oraz wyłączone konektory claude.ai (mniej narzędzi w kontekście). |

## Co trafia do danych

`postep.yaml` (format: `~/edu/analiza/README.md`) dostaje:

- **próby** jak dotąd (`lista[].proby`), także poprawki po podpowiedzi jako osobne próby;
- nową sekcję **`wnioski`**, której czat nie miał: pytania merytoryczne Jakuba, pojęcia, które nie trafiają (`niejasne`), powtarzające się błędy (`blad`) i ich zamknięcie (`zrozumiane`, to samo `pojecie`). Wpisy tylko dopisujemy; „otwarte” wylicza `postep stan`.

Dashboard ignoruje nieznane klucze, więc `wnioski` niczego w nim nie psują; ich pokazanie to osobny krok. Zadania z katalogu PLMS (`catalog/tasks`) styl prowadzi dalej przez `plms` i [`skills/plms-tutor`](../skills/plms-tutor/SKILL.md). Pole `pojecie` używa `id` pojęcia z katalogu, gdy takie istnieje, żeby później dało się połączyć wnioski z grafem.

## Instalacja (raz)

Styl projektu działa tylko w sesjach uruchomionych w tym repo, a nauka odbywa się w `~/edu`, więc styl i skill linkujemy na poziom użytkownika:

```bash
mkdir -p ~/.claude/output-styles ~/.claude/skills ~/edu/.claude
ln -s ~/dev/Jhan-PLMS/.claude/output-styles/tutor.md ~/.claude/output-styles/tutor.md
ln -s ~/dev/Jhan-PLMS/.claude/skills/zapisz ~/.claude/skills/zapisz
cp ~/dev/Jhan-PLMS/tools/postep/edu-settings.json ~/edu/.claude/settings.json
```

Od tej pory sesja Claude Code otwarta w `~/edu` (lub w folderze tematu) startuje w stylu `tutor` i od razu zna stan tematu. Sesja w `~/dev/Jhan-PLMS` zostaje zwykłym Claude Code do pracy nad kodem; nie mieszaj obu ról w jednej sesji. Ręcznie: `/output-style tutor` albo `/config` → Output style.

## Test

```bash
uv run --with ruamel.yaml pytest tests/test_postep.py
uv run -q tools/postep/postep.py stan ~/edu
```
