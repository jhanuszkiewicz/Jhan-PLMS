---
name: zapisz
description: Podsumowanie sesji nauki i dopisanie do postep.yaml (przez narzędzie postep) prób i wniosków z rozmowy, których jeszcze nie zapisano. Use when Jakub kończy naukę, pisze „zapisz”, „kończymy”, albo wywołuje /zapisz.
---

# Zapisz sesję nauki

Cel: nic, czego dowiedziałeś się w tej rozmowie o tym, co Jakub umie i czego nie, nie może zginąć razem z sesją.

1. Ustal folder tematu (`~/edu/<przedmiot>/<NN_temat>`). Uruchom:
   ```bash
   uv run -q $HOME/dev/Jhan-PLMS/tools/postep/postep.py stan <folder>
   ```
   i przeczytaj sekcję `wnioski` oraz próby z dzisiejszą datą w `<folder>/postep.yaml`, żeby wiedzieć, co już jest zapisane.
2. Przejrzyj całą rozmowę od początku i wypisz dla siebie:
   - każde ocenione rozwiązanie lub poprawkę po podpowiedzi → `proba` (nowa próba na każdą poprawkę, z właściwym `--pomoc`);
   - pytania merytoryczne Jakuba → `wniosek --rodzaj pytanie`;
   - pojęcia, które nie trafiały → `wniosek --rodzaj niejasne --pojecie …`;
   - powtarzające się błędy → `wniosek --rodzaj blad --pojecie …`;
   - pojęcia z otwartych wniosków, których Jakub dziś sam poprawnie użył → `wniosek --rodzaj zrozumiane --pojecie <ta sama nazwa>`.
3. Dopisz tylko to, czego brakuje (nie duplikuj). Zasady pól: styl `tutor`, sekcja „Zapis do PLMS” (`~/dev/Jhan-PLMS/.claude/output-styles/tutor.md`). Zadania z katalogu PLMS zapisuj przez `plms` według `~/dev/Jhan-PLMS/skills/plms-tutor/SKILL.md`; sprawdź, że każda otwarta próba ma `end`.
4. Dashboard (lokalny i online) odświeża się sam po każdym zapisie przez `postep`; nie uruchamiaj go ręcznie.
5. Odpowiedz Jakubowi krótko, pełnymi zdaniami: co dziś poszło dobrze, co zostaje otwarte (z nazwami pojęć) i od czego zacząć następnym razem. Na końcu jedna linia kursywą z listą tego, co dopisałeś.
