# 7. Encje

Integracja tworzy jedno urządzenie dla całego pakietu i po jednym urządzeniu dla każdego modułu (slave). Wszystkie urządzenia mają producenta **ENIGMA** i model **LinkBMS HA Integration**; urządzenie pakietu pokazuje wersję integracji jako wersję oprogramowania, a firmware BMS jako wersję sprzętu.

## Nazwy i `entity_id`

`entity_id` powstaje z nazwy urządzenia i nazwy encji:

| Urządzenie | Nazwa urządzenia | Przykład `entity_id` |
|---|---|---|
| pakiet | `LinkBMS <ID>` (ID z BMS, np. `A1B2C3`) | `sensor.linkbms_a1b2c3_state_of_charge` |
| moduł | `LinkBMS bat1-1` | `sensor.linkbms_bat1_1_cell_5_voltage` |

- Raz utworzone `entity_id` nie zmienia się przy aktualizacjach integracji.
- `entity_id` i nazwę można zmienić ręcznie: encja → ⚙️ **Ustawienia**.
- W starszych instalacjach encje pakietu mogą nie mieć ID w nazwie (np. `sensor.linkbms_power`) — obie postacie działają tak samo.

## Grupy na stronie urządzenia

| Grupa | Zawartość |
|---|---|
| **Czujniki** (bez kategorii) | stan baterii |
| **Konfiguracja** | 9 parametrów BMS i Reset BMS |
| **Diagnostyka** | łączność, zasilanie elektroniki, liczniki, limity CAN |

Encje z kategorią „Konfiguracja” i „Diagnostyka” nie pojawiają się w dashboardach generowanych automatycznie przez HA; w ręcznie budowanych kartach działają normalnie.

## Urządzenie pakietu — `LinkBMS <ID>`

### Czujniki

| Encja | Jednostka | Opis | Filtr / uśrednianie |
|---|---|---|---|
| State of charge | % | stan naładowania | — |
| Pack voltage | V | napięcie pakietu | stały próg 0,2 V |
| Current | A | prąd pakietu (+ ładowanie, − rozładowanie) | średnia z okna, skok > 1 A od razu |
| Power | W | moc (+ ładowanie, − rozładowanie) | średnia z okna, skok > 300 W od razu |
| Cell voltage min / max | V | najniższe / najwyższe napięcie ogniwa; atrybut `ogniwo` | próg ogniw |
| Cell voltage delta | V | różnica max − min | próg ogniw |
| Temperature min / max | °C | najniższa / najwyższa temperatura | próg temperatur |
| Capacity remaining | Ah | pozostała pojemność | co 0,1 Ah |
| Status | — | stan BMS, np. `RUNNING` | — |
| Contactors closed | — | styczniki zamknięte (`binary_sensor`) | — |

**Atrybut `ogniwo`** w encjach *Cell voltage min* i *Cell voltage max* wskazuje ogniwo, np. `bat1-3 #7` (moduł bat1-3, ogniwo 7). Zmienia się razem z wartością encji, więc w historii widać, które ogniwo było wtedy najniższe lub najwyższe — także przy krótkiej historii samych ogniw.

### Konfiguracja

9 parametrów BMS (`number`) i **Reset BMS** (`button`) — opis w [6. Parametry BMS](06-parametry-bms.md).

### Diagnostyka

| Encja | Opis | Domyślnie |
|---|---|---|
| String 1 status / String 2 status | stan każdego stringu (`OK` …) | włączona |
| Cycle count | licznik cykli | włączona |
| Ethernet connected / Cloud connected | stan połączeń BMS (`binary_sensor`) | włączona |
| Charge / Discharge current limit (CAN) | limity prądu wysyłane przez CAN do inwertera | **wyłączona** |
| Charge / Discharge voltage limit (CAN) | limity napięcia wysyłane przez CAN do inwertera | **wyłączona** |
| Total cell count / Module count | liczba ogniw / modułów w konfiguracji BMS | **wyłączona** |
| Nominal capacity | pojemność nominalna pakietu | **wyłączona** |
| Energy in / Energy out | liczniki energii z BMS (Ah) | **wyłączona** |
| PDU voltage in / out | napięcia wejścia / wyjścia PDU | **wyłączona** |
| VCC supply | napięcie zasilania elektroniki BMS | **wyłączona** |
| WiFi RSSI | siła sygnału WiFi, dBm | **wyłączona** |

## Urządzenia modułów — `LinkBMS batX-Y`

`X` = numer stringu, `Y` = numer modułu w stringu.

| Encja | Jednostka | Opis | Domyślnie | Grupa historii |
|---|---|---|---|---|
| Cell 1 … N voltage | V | napięcie każdego ogniwa | włączona | ogniwa |
| Voltage | V | napięcie modułu | włączona | moduły |
| Cell delta voltage | mV | różnica max − min ogniw w module | włączona | moduły |
| Cell temperature 1–3 | °C | czujniki temperatury ogniw | włączona | moduły |
| Balancing active | — | balansowanie włączone (`binary_sensor`) | włączona | moduły |
| Balance current | A | prąd balansowania | **wyłączona** | moduły |
| Slave temperature 4–5 | °C | temperatura płytki slave (Diagnostyka) | **wyłączona** | moduły |

„Grupa historii” — której opcji „Historia … (dni)” dotyczy encja ([Konfiguracja](04-konfiguracja.md#historia-napięć-ogniw--historia-encji-modułów)).

### Które ogniwa i moduły dostają encje

- Encje modułów powstają przy **starcie integracji** (restart HA lub przeładowanie integracji) — dla każdego modułu, który BMS raportuje w tym momencie.
- Ogniwo dostaje encję tylko wtedy, gdy przy starcie ma napięcie **powyżej 0,5 V** — nieużywane wejścia (0,000 V) są pomijane.
- Moduł albo ogniwo, które nie odpowiadało przy starcie, dostanie encje po kolejnym przeładowaniu: **Ustawienia → Urządzenia i usługi → LinkBMS → ⋮ → Załaduj ponownie**.

## Encje domyślnie wyłączone

Od wersji 1.1.0 encje oznaczone wyżej jako **wyłączone** są w **nowych instalacjach** domyślnie wyłączone: rzadko potrzebne albo stałe (np. limity CAN, liczba modułów). Wyłączona encja nie ma stanu i nie zapisuje nic do bazy.

**Włączenie:** encja → ⚙️ **Ustawienia** → **Włączona** → Aktualizuj (encja pojawi się po ok. 30 s).
Listę wszystkich encji, także wyłączonych, pokazuje **Ustawienia → Urządzenia i usługi → Encje** z filtrem „Pokaż wyłączone encje”.

**Istniejąca instalacja (aktualizacja z 1.0.x):** encje zostają włączone — integracja nie wyłącza niczego sama. Jeśli ich nie potrzebujesz, wyłącz je ręcznie tak samo (przełącznik **Włączona**). Można zaznaczyć kilka encji naraz na liście encji i wybrać **Wyłącz zaznaczone**.
