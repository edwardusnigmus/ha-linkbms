# 11. Pytania i odpowiedzi

**Czy integracja wymaga internetu albo konta w chmurze producenta?**
Nie. Home Assistant łączy się z BMS bezpośrednio w sieci lokalnej, po HTTP.

**Czy BMS dalej chroni baterię, gdy Home Assistant nie działa?**
Tak. Wszystkie zabezpieczenia (odcięcie przy przepięciu, podnapięciu, temperaturze, nadprądzie) realizuje BMS. Integracja tylko odczytuje dane i zmienia ustawienia, gdy o to poprosisz.

**Czy mogę dalej używać panelu WWW BMS?**
Tak. Zmiany zrobione w panelu WWW są widoczne w HA w ciągu minuty, a przed każdym zapisem z HA integracja pobiera aktualną konfigurację. Jeśli ten sam parametr zmieniono w międzyczasie w panelu, zapis z HA jest wstrzymywany i pojawia się powiadomienie. Nie zmieniaj parametrów w obu miejscach jednocześnie — [szczegóły](06-parametry-bms.md#zmiany-z-panelu-web-bms).

**Czy zmiana parametru w HA trafia do BMS od razu?**
4 s po ostatniej zmianie — wszystkie zmiany z tego czasu idą jednym zapisem. Szczegóły: [Parametry BMS](06-parametry-bms.md#jak-działa-zapis).

**Dlaczego moc w HA zmienia się co 30 s, a w panelu WWW co sekundę?**
HA pokazuje średnią z 30 s (szum pomiaru nie trafia do bazy). Duży skok mocy jest pokazywany od razu. Można to wyłączyć: [Konfiguracja](04-konfiguracja.md#okno-uśredniania-mocy-i-prądu).

**Czy krótka historia ogniw oznacza utratę danych?**
Szczegółowy przebieg napięcia ogniwa jest trzymany przez ustawioną liczbę dni (domyślnie 1). Godzinowe minimum, średnia i maksimum każdego ogniwa zostają bezterminowo w statystykach, a min/max ogniw pakietu (z nazwą ogniwa) ma pełną historię.

**Czy mogę ustawić krótszą historię dla innych encji?**
W integracji: dla ogniw i dla encji modułów. Dla dowolnych encji — usługa `recorder.purge_entities` w automatyzacji uruchamianej raz na dobę ([Historia i baza danych](05-historia-i-baza-danych.md#natychmiastowe-zmniejszenie-bazy)).

**Mam kilka BMS. Czy mogę dodać każdy?**
Tak — każdy BMS dodaje się jako osobną integrację; urządzenia pakietu rozróżnia ID BMS. Moduły obu BMS nazywają się tak samo (`bat1-1` …), więc encje modułów drugiego BMS dostaną końcówkę `_2` (np. `sensor.linkbms_bat1_1_voltage_2`) — warto zmienić nazwy jego urządzeń modułów (np. „LinkBMS B bat1-1”) i przy pytaniu HA zaktualizować też `entity_id`.

**Dołożyłem moduł. Co teraz?**
Gdy BMS go raportuje: **LinkBMS → ⋮ → Załaduj ponownie** — pojawi się nowe urządzenie z encjami.

**Zmieniłem router i BMS ma inny adres IP.**
**LinkBMS → ⋮ → Zmień konfigurację** — encje i historia zostają ([Konfiguracja](04-konfiguracja.md#zmiana-adresu-bms)).

**Gdzie znajdę wersję integracji?**
Strona urządzenia „LinkBMS &lt;ID&gt;” → wersja oprogramowania. Wersja firmware BMS — wersja sprzętu na tej samej stronie.

**Czy integracja działa z inną chemią niż LiFePO4?**
Tak — integracja pokazuje to, co raportuje BMS. Do dopasowania są tylko progi w przykładowych automatyzacjach i kolory kafelków ogniw w przykładowym dashboardzie.

**Czy po aktualizacji muszę zmieniać dashboard?**
Nie — `entity_id` nie zmienia się w wersjach 1.x. Wyjątek: encje, które sam wyłączysz.
