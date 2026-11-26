# Jhan-PLMS — plan prac

Stan na 26 listopada 2026. Model danych opisuje [ONTOLOGY.md](ONTOLOGY.md) (v0.2).

## Cel

Osobisty system nauki, który:

- prowadzi **graf pojęć** łączący się między przedmiotami (wspólne pojęcia, aliasy, zależności dydaktyczne);
- przy każdym pojęciu pokazuje **kompetencje** i ich stan: co umiem samodzielnie, co z pomocą, czego nie sprawdzono;
- analizuje **mocne i słabe strony** na podstawie dowodów z moich odpowiedzi, a nie jednej liczby „poziomu”;
- daje **ćwiczenia**: zadania otwarte z rubryką, quizy ABCD i powtórki rozłożone w czasie;
- pamięta przebieg nauki między sesjami i uzasadnia, co robić dalej.

## Zasady

- Najpierw jedna pełna ścieżka na małym zakresie (diagonalizacja $2\times2$), potem rozbudowa.
- Dane w zwykłych plikach w git. Zdarzenia (próby, podpowiedzi, obserwacje) tylko dopisujemy; oceny i widoki są z nich wyliczane.
- Tutor (LLM) zmienia dane wyłącznie przez narzędzie z walidacją, nie edytuje plików ręcznie.
- Daty powtórek i obliczenia liczy kod. Rachunki w zadaniach sprawdzamy w `sympy`.
- Elementy ontologii bez potrzeby w pilotażu (SKOS/OWL/SHACL, modele DINA, skala setek tysięcy węzłów) odkładamy.

## Etapy

### Etap 0 — repozytorium
- [x] Repo `Jhan-PLMS` na GitHubie, `CLAUDE.md` z odnośnikiem do mapy w ClaudeVault.
- [x] `docs/ONTOLOGY.md` i ten plan.
- [ ] Decyzja o danych z dawnego projektu ALS (`~/edu/adv_learning_system`): mapa AL2 (31 umiejętności), `srs.py`, obserwacja `al.span`.

### Etap 1 — schemat danych i narzędzie zapisu
- [ ] Schemat: pojęcie, kompetencja, zadanie (z rubryką i metodami), próba (zdarzenia), obserwacja, ocena kompetencji, typowy błąd.
- [ ] Relacje: „podstawa do” (zwykła/ścisła), „pomaga”, przynależność do działu; każda z zakresem i źródłem.
- [ ] Przykład testowy: scenariusz $T_E$ z ONTOLOGY.md zapisany jako dane.
- [ ] Narzędzie (CLI lub rozszerzenie Pi): zapis próby, podpowiedzi i obserwacji, walidacja, polecenie „co dalej”.

### Etap 2 — tutor w Pi
- [ ] Podpięcie `quiz`, `md-log` i skilla `teach` z [amosblomqvist/learn](https://github.com/amosblomqvist/learn), dostosowanych do zapisu prób.
- [ ] Zadania otwarte oceniane według rubryki, z zapisem odpowiedzi przed i po podpowiedzi.
- [ ] Wyniki quizów automatycznie zapisywane jako obserwacje.
- [ ] **Kryterium odbioru:** w nowej sesji tutor, korzystając tylko z zapisu, odtwarza rekomendację i jej uzasadnienie.

### Etap 3 — graf, analiza, powtórki
- [ ] Widok grafu pojęć ze stanem kompetencji (na start Obsidian lub Mermaid).
- [ ] Raport mocnych i słabych stron: po działach, z odwołaniem do obserwacji, ze zmianą w czasie.
- [ ] Harmonogram powtórek per kompetencja, liczony z samodzielnych obserwacji.
- [ ] Typowe błędy jako węzły grafu, używane także jako dystraktory w quizach.

### Etap 4 — pilotaż (algebra liniowa 2)
- [ ] 6–10 krótkich zadań, dwie sesje; druga z nowymi przykładami i zadaniem w innym kontekście.
- [ ] Ocena trafności obserwacji, przydatności prób rozróżniających i odtwarzalności wniosków.
- [ ] Rewizja ziarnistości kompetencji i reguł gromadzenia obserwacji; ONTOLOGY v0.3.

### Etap 5 — aplikacja i kolejne przedmioty
- [ ] Aplikacja webowa: interaktywna mapa pojęć (np. Cytoscape.js) i panel zadań.
- [ ] Kolejne przedmioty i połączenia między nimi przez wspólne pojęcia.
- [ ] Generowanie wariantów zadań z weryfikacją rachunków.

## Otwarte pytania

- Format plików danych (YAML/JSON/JSONL) i układ katalogów.
- Narzędzie zapisu: skrypt Python czy rozszerzenie Pi w TypeScript.
- Progi opanowania i siła dowodu po różnych podpowiedziach — do ustalenia na danych z pilotażu.
- Skąd brać zadania: materiały z zajęć, warianty parametryczne, generowanie przez AI.
