# Schemat danych v0.1

Realizacja modelu z [ONTOLOGY.md](ONTOLOGY.md) w zakresie etapu 1 ([ROADMAP.md](ROADMAP.md)). Dane dzielą się na dwie części:

| Część | Gdzie | Format | Kto zmienia |
| --- | --- | --- | --- |
| **Katalog** — pojęcia, kompetencje, zadania, typowe błędy | `catalog/` w repo (publiczny) | YAML, jeden plik na element | ręcznie lub przez tutora, z przeglądem w git |
| **Dziennik** — próby, odpowiedzi, wskazówki, obserwacje, rekomendacje | `$PLMS_DATA/events.jsonl`, domyślnie `~/edu/plms-data` (prywatny, poza repo) | JSONL, tylko dopisywanie | wyłącznie przez `plms` |

Stan kompetencji, raporty i graf **nie są zapisywane** — `plms` wylicza je z katalogu i dziennika.

## Katalog

Plik `catalog/<folder>/<id>.yaml`. `id` jest równe nazwie pliku i unikalne w całym katalogu, więc odwołania nie potrzebują typu. Każdy element ma `rev` (dodatnia liczba całkowita): zmiana kryterium, zakresu lub mapowania podnosi `rev`, a stabilne `id` zachowuje historię. Treść z LaTeX-em najlepiej zapisywać blokiem `|` — w zwykłym napisie YAML `: ` psuje parsowanie.

### Pojęcie (`concepts/`)
`id`, `rev`, `name`, `aliases`, `definition`, `modules` (lista działów/przedmiotów — pojęcie może należeć do kilku), opcjonalnie `relations`.

### Kompetencja (`competencies/`)
`id`, `rev`, `concepts` (pojęcia, przy których się pojawia), `action` (czynność), `scope` (zakres przypadków), `conditions`, `success_criterion`, opcjonalnie `relations`.

### Relacje
Zapisane na węźle **zależnym**, wskazują węzeł wcześniejszy. Łączą pojęcie z pojęciem albo kompetencję z kompetencją.

| `type` | Znaczenie | Pola |
| --- | --- | --- |
| `builds_on` | cel jest podstawą do nauki tego węzła; `strict: true` = twarde wymaganie | `target`, `strict`, `scope`, `rationale`, `source` |
| `helped_by` | cel pomaga, inne drogi pozostają otwarte | `target`, `scope`, `rationale`, `source` |

`rationale` i `source` są wymagane. Walidacja odrzuca cykl z relacji ścisłych i ostrzega o cyklu z relacji zwykłych.

### Zadanie (`tasks/`)
`id`, `rev`, `title`, `prompt`, `allowed_help`, `diagnostic_target` (kompetencja lub `null`), `criteria`, `methods`, `reference_solution`, `source`, opcjonalnie `notes`.

- **Metoda:** `id`, `description`, `requires` — zbiór kompetencji $R_m$. Idealne wykonanie zadania to $\bigvee_m \bigwedge_{c\in R_m} c$.
- **Kryterium:** `id`, `description`, `accept` oraz **jedno z**:
  - `competency` — kryterium zawsze daje dowód o tej kompetencji;
  - `by_method: {metoda: kompetencja}` — mapowanie zależy od drogi rozwiązania (np. `ta_diagonalize_symmetric`).

  Walidacja wymaga, żeby kompetencja kryterium należała do `requires` każdej metody, której dotyczy.

### Typowy błąd (`misconceptions/`)
`id`, `rev`, `name`, `description`, `competencies`, `probe` (jak go sprawdzić). Obserwacja może wskazać typowy błąd; `plms status` podpowiada go przy kompetencji z trudnością.

## Dziennik zdarzeń

Każde zdarzenie: `id` (kolejne `e00001`, `e00002`, …), `ts` (ISO 8601), `type`, opcjonalnie `session`. Próba to `id` jej zdarzenia `attempt_start`, obserwacja to `id` zdarzenia `observation`. Zdarzeń nie edytujemy.

| `type` | Pola | Uwagi |
| --- | --- | --- |
| `attempt_start` | `task`, `task_rev` | wersja zadania (a więc rubryki i mapowania) z chwili próby |
| `response` | `attempt`, `text` | kolejne odpowiedzi w próbie, także poprawki |
| `hint` | `attempt`, `text` | udzielona wskazówka |
| `attempt_end` | `attempt` | po nim próba nie przyjmuje zdarzeń |
| `observation` | `attempt`, `criterion`, `competency`, `method`?, `result` (`pass`/`partial`/`fail`), `evidence` (id odpowiedzi), `excerpt`, `note`?, `misconception`?, `rater` | `competency` wylicza `plms` z mapowania; przy nieznanej metodzie zostaje puste |
| `observation_revision` | `revises`, `reason`, `rater` + zmieniane pola (`result`, `method`, `competency`, `excerpt`, `note`, `misconception`) | nowa interpretacja z odwołaniem do pierwotnej obserwacji |
| `recommendation` | `competency`, `task`, `rationale`, `refs` (id obserwacji), `hypotheses`?, `decides`? | `decides`: jakie odpowiedzi rozstrzygną między hipotezami, zapisane przed próbą |

**Samodzielnie czy z pomocą** nie jest polem — wynika z kolejności: obserwacja jest „po wskazówce”, jeśli w tej samej próbie wskazówka poprzedza odpowiedź `evidence`. Dzięki temu tutor nie może tego pomylić.

Każde nowe zdarzenie jest walidowane razem z całym dziennikiem (istniejące odwołania, kryterium zadania, zgodność kompetencji z mapowaniem, zamknięte próby) i odrzucane przy błędzie.

## Widoki wyliczane

- **Stan kompetencji** (tymczasowa reguła, progi ustalimy po pilotażu): bierzemy najnowszą próbę z samodzielnymi obserwacjami tej kompetencji — `potwierdzona samodzielnie`, jeśli wszystkie są `pass`, inaczej `trudność`. Bez samodzielnych obserwacji: `tylko z pomocą` (jest `pass` po wskazówce) albo `trudność`. Bez obserwacji: `niesprawdzona`.
- **Niesprawdzone kryteria:** kryteria zadań z katalogu mapowane na kompetencję, których jeszcze nie obserwowano.
- **Kandydaci do diagnozy:** przy trudności — podstawy z `builds_on` z ich stanem i powiązane typowe błędy.
- **Co dalej:** ostatnia rekomendacja z przesłankami (fragmenty odpowiedzi, wskazówki) i poleceniem zadania; status `otwarta` lub `rozpoczęta`.
- **Graf:** Mermaid z pojęciami, kompetencjami (kolor = stan) i relacjami (`-->` zwykła, `==>` ścisła, `-.->` pomaga).

## Polecenia

```bash
uv sync                                   # instalacja
uv run plms validate                      # katalog + dziennik
uv run plms show te_eigenspace_b --no-solution
A=$(uv run plms start te_eigenspace_b)    # → e00001
uv run plms response "$A" '...'           # → id odpowiedzi
uv run plms hint "$A" '...'
uv run plms observe "$A" --criterion E2 --evidence e00002 --result fail --excerpt '...'
uv run plms revise e00007 --reason '...' --result partial
uv run plms recommend --competency ... --task ... --refs e00007,e00008 --rationale '...'
uv run plms status [kompetencja] [--all]
uv run plms next
uv run plms graph > graph.mmd
```

Zmienne środowiskowe: `PLMS_DATA`, `PLMS_CATALOG`, `PLMS_SESSION`, `PLMS_TS`. Pełny przykład: [`examples/te_scenario.sh`](../examples/te_scenario.sh).

## Poza zakresem v0.1

Harmonogram powtórek, raport po działach, integracja z Pi (`quiz`, skill tutora), aplikacja webowa — etapy 2–5 w [ROADMAP.md](ROADMAP.md).
