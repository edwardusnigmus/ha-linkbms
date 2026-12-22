# 4. Konfiguracja

Ustawienia integracji zmienia się z poziomu interfejsu HA — bez edycji YAML i bez restartu.

**Ustawienia → Urządzenia i usługi → LinkBMS**:

| Gdzie | Co |
|---|---|
| **Konfiguruj** | interwał odczytu, uśrednianie, filtr szumu, długość historii |
| **⋮ → Zmień konfigurację** | adres BMS |
| **⋮ → Pobierz diagnostykę** | plik diagnostyki do zgłoszenia problemu |
| **⋮ → Załaduj ponownie** | ponowne uruchomienie integracji (np. po dołożeniu modułu) |

## Opcje (Konfiguruj)

Wszystkie zmiany działają od razu po zapisaniu formularza.

### Interwał odczytu

Jak często integracja pobiera pomiary (`/data.json`) z BMS: **1–30 s**, domyślnie **10 s**.

- Krótszy interwał — szybsza reakcja automatyzacji na zmianę stanu baterii, ale więcej zapytań do BMS.
- Dla magazynu energii 5–10 s w zupełności wystarcza. Przy 1–2 s BMS częściej nie odpowiada na pojedyncze zapytania.
- Ustawienia BMS (`/config.json`) są odczytywane niezależnie: co 60 s i od razu po każdym zapisie z HA.

### Okno uśredniania mocy i prądu

**0–120 s**, domyślnie **30 s**.

Pomiar mocy i prądu w BMS „drga” przy każdym odczycie (np. −900 W ± 50 W). Zamiast każdego odczytu do HA trafia **średnia z okna**:

- co 30 s encje **Power** i **Current** dostają średnią z odczytów z tych 30 s,
- **skok** większy niż **300 W** (moc) lub **1 A** (prąd) jest pokazywany **od razu** — włączenie dużego odbiornika czy start ładowania widać bez opóźnienia,
- energia liczona z mocy (np. pomocnikiem „Całka Riemanna”) różni się od liczonej z każdego odczytu o mniej niż 1 %.

`0` = każdy odczyt trafia do HA (jak w wersjach przed 1.1.0).

### Filtr szumu pomiaru

BMS raportuje napięcia ogniw z dokładnością 1 mV. Odczyty wahają się o ±1 mV, a gdy napięcie powoli się zmienia (ładowanie, rozładowanie), szum daje wahania o 2 mV. Przy kilkudziesięciu–kilkuset ogniwach to setki tysięcy zbędnych wpisów w bazie na dobę.

Zasada: **encja zmienia stan dopiero wtedy, gdy nowa wartość różni się od pokazywanej o więcej niż próg.** Realne zmiany są zapisywane normalnie, znika szum.

| Opcja | Domyślnie | Dotyczy |
|---|---|---|
| **Ignoruj zmiany napięcia ogniw do (mV)** | 2 mV | każde ogniwo, min/max ogniwa pakietu, delta ogniw pakietu i modułów |
| **Ignoruj zmiany napięcia modułów do (V)** | 0,05 V | napięcie każdego modułu |
| **Ignoruj zmiany temperatury do (°C)** | 0,1 °C | temperatury ogniw i płytek, min/max temperatur |

- `0` = zapisuj każdą zmianę.
- Przykład dla 2 mV: 3,341 → 3,343 V — bez zmiany stanu; 3,341 → 3,344 V — zmiana od razu.
- Pokazywana wartość może różnić się od bieżącego odczytu BMS najwyżej o wartość progu.

Encje bez opcji, ze **stałym** progiem:

| Encja | Próg |
|---|---|
| Pack voltage (napięcie pakietu) | 0,2 V |
| PDU voltage in / out | 0,5 V |
| VCC supply | 0,3 V |
| WiFi RSSI | 5 dBm |
| Capacity remaining | zaokrąglenie do 0,1 Ah |

**Bez filtra:** SOC, status, styczniki, liczniki — każda zmiana jest istotna.

### Historia napięć ogniw / Historia encji modułów

**0–30 dni.** Domyślnie: ogniwa **1 dzień**, moduły **0** (pełna historia).

Home Assistant przechowuje historię wszystkich encji przez ten sam czas (domyślnie 10 dni) i nie pozwala ustawić go dla pojedynczej encji. Ta opcja skraca historię wybranej grupy encji LinkBMS:

- raz na dobę (o 03:47) i kilka minut po starcie integracja usuwa starszą historię grupy,
- po zmianie opcji — od razu,
- **statystyki długoterminowe zostają** (godzinowe minimum, średnia, maksimum) — wykresy statystyk z miesięcy dalej działają.

| Grupa | Encje |
|---|---|
| **Ogniwa** | napięcie każdego ogniwa (`Cell N voltage`) |
| **Moduły** | pozostałe encje modułów: napięcie, delta ogniw, temperatury, prąd i stan balansowania |

Encje pakietu (SOC, moc, min/max ogniw, temperatury min/max…) zawsze mają pełną historię.

`0` = historia jak dla całej bazy HA. Szczegóły i wyliczenia: [5. Historia i baza danych](05-historia-i-baza-danych.md).

## Zmiana adresu BMS

Gdy BMS dostanie inny adres IP (np. po wymianie routera):

1. **⋮ → Zmień konfigurację** → nowy adres.
2. Integracja łączy się pod nowym adresem i sprawdza po ID urządzenia, czy odpowiada **ten sam** BMS.
3. Po potwierdzeniu integracja przeładowuje się z nowym adresem.

Encje, nazwy, historia i opcje zostają. Jeśli pod nowym adresem odpowie inny BMS albo żaden — adres się nie zmienia.

ID jest sprawdzane także później, przy każdym odczycie. Gdy pod zapisanym adresem odpowie inny LinkBMS, integracja wstrzymuje odczyt, zapis i Reset i pokazuje powiadomienie — patrz [Rozwiązywanie problemów](10-rozwiazywanie-problemow.md#powiadomienie-linkbms--inne-urządzenie).

## Diagnostyka

**⋮ → Pobierz diagnostykę** — plik JSON z:

- wersją integracji i ustawieniami (interwał, opcje),
- odpowiedziami BMS: `/data.json` i `/config.json`,
- danymi po przetworzeniu przez integrację,
- stanem kolejki zapisu parametrów.

Dołącz go do [zgłoszenia błędu](https://github.com/edwardusnigmus/ha-linkbms/issues/new/choose). Adres i ID BMS są w pliku zastąpione przez `**REDACTED**` (od 1.1.6). Pliki pobrane ze starszych wersji zawierają je jawnie — usuń je przed publikacją.

## Pojedyncze nieudane odczyty

BMS co jakiś czas nie odpowiada na pojedyncze zapytanie. Integracja trzyma wtedy ostatnie wartości przez **30 s**; encje przechodzą w stan „niedostępne” dopiero, gdy BMS nie odpowiada dłużej. Dzięki temu krótkie przerwy nie robią dziur na wykresach ani zbędnych wpisów w bazie.
