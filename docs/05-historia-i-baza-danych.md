# 5. Historia i baza danych

Duży pakiet to dużo encji: 8 modułów po 16 ogniw daje ponad 240 encji, a BMS jest odpytywany co kilka sekund. Bez ograniczeń integracja potrafi stać się jedną z największych pozycji w bazie Home Assistant. Ten rozdział wyjaśnia, skąd biorą się zapisy i jak je ograniczyć bez utraty informacji.

## Jak HA zapisuje historię

- **Stany** (tabela `states`) — każdy **nowy** stan encji to jeden wiersz. Jeśli wartość się nie zmienia, wiersza nie ma. HA trzyma stany przez `purge_keep_days` (domyślnie **10 dni**) — jedno ustawienie dla całej bazy.
- **Statystyki** (tabele `statistics`, `statistics_short_term`) — dla encji z miarą (napięcie, prąd, temperatura…) HA co 5 minut i co godzinę zapisuje minimum, średnią i maksimum. Godzinowe statystyki są przechowywane **bez limitu czasu** i są małe.

Wniosek: rozmiar bazy zależy od tego, **jak często zmieniają się stany encji** i **jak długo są trzymane**.

## Skąd biorą się zapisy

Przy odczycie co 2 s bez filtrów najwięcej wpisów dają, od największej grupy:

| Encje | Przyczyna |
|---|---|
| Napięcia ogniw | szum ±1 mV wokół zmieniającego się napięcia; encji jest najwięcej |
| Moc i prąd | wartość drga przy każdym odczycie |
| Przerwy w komunikacji | jeden nieudany odczyt przełącza wszystkie encje na „niedostępne” i z powrotem |
| Napięcia modułów i pakietu | wahania o setne i dziesiąte części wolta |
| Pozostała pojemność, PDU, VCC, RSSI | drobne wahania bez znaczenia dla użytkownika |
| Temperatury, SOC, min/max ogniw | w większości prawdziwe zmiany |

## Jak integracja je ogranicza (od 1.1.0)

| Mechanizm | Efekt |
|---|---|
| Uśrednianie mocy i prądu (okno 30 s, skok od razu) | jeden wpis na okno zamiast wpisu na odczyt |
| Tolerancja pojedynczych nieudanych odczytów (30 s) | brak zbędnych wpisów i dziur na wykresach |
| Próg ogniw 2 mV | pomija szum ±1 mV |
| Próg modułów 0,05 V | pomija wahania o setne części wolta |
| Stałe progi: pakiet, PDU, VCC, RSSI; pojemność co 0,1 Ah | pomija drobne wahania |

Razem przy dużym pakiecie i odczycie co 2 s daje to zwykle kilka razy mniej zapisów; dokładny wynik zależy od pakietu i ustawień.

Do tego **krótsza historia ogniw** (domyślnie 1 dzień): ogniwa — największa grupa — są trzymane przez dobę zamiast 10 dni.

## Zalecane ustawienia

| Pakiet | Ogniwa | Moduły | Historia ogniw | Historia modułów |
|---|---|---|---|---|
| mały (do 4 modułów) | 2 mV | 0,05 V | 1–3 dni | 0 (pełna) |
| duży (8+ modułów) | 2–3 mV | 0,05 V | 1 dzień | 1–3 dni |
| analiza ogniw (np. szukanie słabego ogniwa) | 1–2 mV | 0,05 V | 3–7 dni | 0 |

Przy krótkiej historii ogniw nadal masz:

- **statystyki długoterminowe** każdego ogniwa — karta „Wykres statystyk” pokaże min/średnią/max z tygodni i miesięcy,
- **pełną historię min/max/delty ogniw pakietu** — z atrybutem `ogniwo`, który wskazuje, które ogniwo było najniższe/najwyższe (np. `bat1-3 #7`).

## Dlaczego nie wykluczać encji z recordera

W `configuration.yaml` można wykluczyć encje z zapisu (`recorder: exclude:`). **Nie zalecamy tego dla LinkBMS**: wykluczona encja nie ma też statystyk długoterminowych, więc znikają wykresy z długiego okresu. Opcje integracji (filtr, uśrednianie, krótsza historia) zmniejszają bazę bez tej straty.

## Natychmiastowe zmniejszenie bazy

Po zmianie ustawień baza zmniejsza się stopniowo — stare wpisy znikają, gdy minie czas przechowywania. Żeby od razu usunąć starą historię wybranych encji, użyj usługi `recorder.purge_entities` (**Narzędzia deweloperskie → Akcje**):

```yaml
action: recorder.purge_entities
data:
  entity_globs:
    - sensor.linkbms_*_cell_*_voltage   # napięcia ogniw
  keep_days: 1
```

```yaml
action: recorder.purge_entities
target:
  entity_id:
    - sensor.linkbms_power      # dopasuj do swoich entity_id
    - sensor.linkbms_current
data:
  keep_days: 2
```

Usuwane są tylko stany; statystyki zostają. Plik bazy (SQLite) nie zmniejsza się od razu — miejsce jest używane ponownie, a plik kurczy się po `recorder.purge` z `repack: true` (HA robi to też automatycznie raz w miesiącu).

## Jak sprawdzić efekt

- **Narzędzia deweloperskie → Statystyki** — lista encji ze statystykami.
- **Historia** wybranej encji z ostatniej doby — gęstość punktów na wykresie.
- Dodatek lub integracja do analizy bazy (np. raport rozmiaru encji) — liczba wpisów na encję na dobę.
