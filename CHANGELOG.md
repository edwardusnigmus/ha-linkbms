# Changelog

Numeracja: `MAJOR.MINOR.PATCH`
- **PATCH** (1.0.**x**) — poprawki błędów i drobne zmiany, bez zmian w encjach
- **MINOR** (1.**x**.0) — nowe funkcje, nowe encje, zgodne wstecz
- **MAJOR** (**x**.0.0) — zmiany łamiące zgodność (np. zmiana `unique_id`, usunięte encje)

## 1.1.9 — 2026-12-22
Numer 1.1.8 pominięty. Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Zmiana zrobiona w panelu WWW nie jest po cichu nadpisywana.** Gdy ten sam parametr zmieniono w panelu, zanim HA wysłał swoją zmianę, zapis jest wstrzymywany, a powiadomienie podaje obie wartości
- Gdy po zapisie BMS podaje jeszcze inną wartość niż stara i wysłana, HA pokazuje ją od razu, a nie po 30 s
- Dokumentacja opisuje przypadek, którego nie da się wykryć: zapis z panelu w tej samej chwili co zapis z HA

## 1.1.7 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Zmiana adresu BMS** (⋮ → Zmień konfigurację) nie wywołuje w logu ostrzeżenia o przestarzałym API („has an update listener and should use it for scheduling a reload”) i przeładowuje integrację tylko raz
### Dodane
- Test startowy na najnowszym HA sprawdza też zmianę adresu

## 1.1.6 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Plik diagnostyki nie zawiera adresu i ID BMS** — są zastąpione przez `**REDACTED**` we wszystkich miejscach, także w nazwie wpisu. Maskowane są również prywatne adresy IP oraz pola z hasłami i nazwą sieci, gdyby BMS je podawał
- Opis: integracja jest nieoficjalna i nie jest związana z LinkBMS

## 1.1.5 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Reset BMS nie wchodzi w trakcie zapisu parametrów** — czeka na jego koniec, a gdy zmiana dopiero czeka na wysłanie (4 s), kończy się błędem z prośbą o ponowienie
- Drugie naciśnięcie w trakcie trwającego Resetu nie wysyła kolejnej komendy
- Brak odpowiedzi na Reset (BMS restartuje się i zrywa połączenie) nie jest już błędem, tylko ostrzeżeniem w logu
- Przykładowy dashboard: Reset BMS pyta o potwierdzenie. W już używanym dashboardzie trzeba podmienić ten fragment ręcznie

## 1.1.4 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Wynik zapisu zawsze wynika z odczytu BMS:**
  - po zapisie `/config.json` jest czytany od razu i co 3 s, aż BMS potwierdzi wartości (wcześniej jeden odczyt, a następny po 60 s)
  - brak odpowiedzi na zapis (timeout, zerwane połączenie) nie oznacza już błędu — integracja sprawdza, co BMS zapisał
  - gdy po 30 s BMS nadal podaje inną wartość, pojawia się powiadomienie z wartością wysłaną i wartością z BMS (wcześniej tylko wpis w logu)
  - gdy BMS nie odpowiada na odczyt, powiadomienie mówi, że wynik jest nieznany; rozstrzyga go pierwszy udany odczyt
- Kolejna zmiana, wysłana zanim BMS pokaże poprzednią, nie cofa poprzedniej
- Parametry BMS są odczytywane od razu także wtedy, gdy HA startuje w ciągu minuty od włączenia komputera

## 1.1.3 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Integracja sprawdza ID BMS** przy każdym odczycie oraz przed zapisem parametrów i Resetem. Gdy pod adresem odpowie inny LinkBMS (np. po zmianie adresów w routerze):
  - encje od razu przechodzą na „niedostępne”, bez danych z obcego urządzenia
  - zapis i Reset nie są wysyłane
  - pojawia się powiadomienie **„LinkBMS — inne urządzenie”**, które znika po powrocie właściwego BMS
- Reset BMS wymaga odpowiedzi `/data.json` tuż przed wysłaniem komendy

## 1.1.2 — 2026-12-22
Encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- **Zapis do BMS odrzuca `nan`** — np. gdy szablon w `number.set_value` bierze wartość z sensora o stanie `nan`. Wcześniej taka wartość przechodziła walidację i trafiała do BMS
- Zakres każdej zmienianej wartości jest sprawdzany w integracji dwa razy: przy zmianie i tuż przed wysłaniem do BMS
- Zapis jest wstrzymywany także wtedy, gdy jeden z parametrów napięcia lub prądu odczytanych z BMS nie jest poprawną liczbą

## 1.1.1 — 2026-12-22
Wersja porządkuje repozytorium. Działanie integracji, encje, `entity_id`, `unique_id` i historia bez zmian.
### Poprawione
- Dokumentacja, dane testowe i przykłady nie zawierają danych z prawdziwej instalacji: przykładowe ID to `A1B2C3`, `tests/fixtures/config.json` ma fikcyjne wartości, a opisy zapisów do bazy są ogólne
- Przykładowy dashboard: kolory ogniw dla zakresu 3,20–3,45 V zamiast wąskiego okna jednego pakietu
- Testy na GitHubie: zgodna wersja `habluetooth` (HA 2026.10), walidacja HACS pomijana, dopóki repozytorium jest prywatne
### Dodane
- Test `tests/test_repo_data.py`: zatrzymuje ID BMS i adresy IP inne niż przykładowe

## 1.1.0 — 2026-12-20
Wersja kilkukrotnie ogranicza liczbę zapisów do bazy Home Assistant przy dużym pakiecie i krótkim interwale odczytu.
### Dodane
- **Okno uśredniania mocy i prądu** (opcja, domyślnie 30 s): do HA trafia średnia z okna, skok > 300 W / 1 A — od razu; 0 = każdy odczyt. Energia liczona z mocy różni się o < 1 %
- **Historia napięć ogniw (dni)** (opcja, domyślnie 1) i **Historia encji modułów (dni)** (opcja, domyślnie 0 = pełna): integracja co noc i po zmianie opcji usuwa starszą historię grupy (`recorder.purge_entities`); statystyki długoterminowe zostają (sprawdzone testem na prawdziwym recorderze)
- Atrybut **`ogniwo`** w *Cell voltage min* / *Cell voltage max* (np. `bat1-3 #7`) — zmienia się tylko razem ze stanem
- Encje rzadko potrzebne lub stałe **domyślnie wyłączone w nowych instalacjach**: WiFi RSSI, VCC, PDU in/out, limity CAN, liczba ogniw/modułów, pojemność nominalna, energia in/out, prąd balansowania, temperatury płytek slave (istniejące instalacje bez zmian)
- Podręcznik użytkownika po polsku w `docs/` (12 rozdziałów), SECURITY.md, CODE_OF_CONDUCT.md, szablon pytania, CODEOWNERS, kategorie notatek do wydań, .editorconfig
- Testy: uśrednianie, skoki, tolerancja błędów, skracanie historii, statystyki po skróceniu historii; test na prawdziwym HA z recorderem i formularzem opcji
### Poprawione
- **Pojedynczy nieudany odczyt** nie zmienia już wszystkich encji na „niedostępne” — ostatnie wartości są trzymane przez 30 s (wcześniej: zbędne zapisy i dziury na wykresach)
- Filtry dla encji bez filtra lub ze zbyt małym progiem: napięcie pakietu 0,2 V, PDU 0,5 V, VCC 0,3 V, WiFi RSSI 5 dBm; pozostała pojemność co 0,1 Ah (było 0,01 Ah)
### Zmienione
- Domyślne progi: ogniwa **2 mV** (było 1 mV — szum ±1 mV daje wahania o 2 mV), moduły **0,05 V** (było 0,03 V); poprawione opisy w formularzu. Zapisane wcześniej opcje się nie zmieniają
- Dokumentacja przeniesiona do ponumerowanych rozdziałów (`docs/01-wprowadzenie.md` …)
- `entity_id` i `unique_id` bez zmian

## 1.0.11 — 2026-12-03
### Poprawione
- Ostrzeżenia HA 2026.12: `DeviceInfo` jest teraz klasą danych, a słownikowe użycie jest przestarzałe (koniec w HA 2027.12):
  - *„reads `DeviceInfo.__required_keys__`; use `dataclasses.fields()` instead”*
  - *„calls `DeviceInfo.keys()` or unpacks it; use `as_dict()` instead”*
  - *„sets `DeviceInfo['via_device_id']`; set the attribute instead”*
  - opis urządzeń budowany jest z gotowego zestawu argumentów (`DeviceInfo(**kwargs)`) — działa tak samo na starszym HA (TypedDict) i na HA 2026.12+ (dataclass)
- Hassfest 2026.12: usunięty `brand/logo.png` identyczny z `brand/icon.png` (HA używa ikony, gdy logo nie ma)
- Urządzenia, encje, `entity_id` i `unique_id` bez zmian; aktualizacja z 1.0.9 i 1.0.10 bez duplikatów urządzeń
### Dodane
- `scripts/smoke_real_ha.py` i workflow **Test na najnowszym HA**: co tydzień instaluje najnowszy Home Assistant z PyPI, uruchamia go z integracją i udawanym BMS i kończy się błędem przy każdym ostrzeżeniu dotyczącym linkbms. Pakiet testowy pytest bywa o 1–2 wersje HA w tyle — ten test wyłapuje zmiany w nowych HA od razu

## 1.0.10 — 2026-11-21
### Poprawione
- Ostrzeżenie HA 2026.9+: *„calls `device_registry.async_get_or_create` with a deprecated `via_device` parameter; use `via_device_id` instead … will stop working in Home Assistant 2027.8.0”*
  - urządzenie pakietu jest tworzone w rejestrze przed modułami, a moduły wskazują na nie przez `via_device_id` (ID urządzenia w rejestrze)
  - na HA starszym niż 2026.9 (bez `via_device_id`) integracja dalej używa `via_device` — sprawdzone na HA 2026.2 i 2026.10
  - moduły pozostają podłączone do urządzenia pakietu; urządzenia, encje, `entity_id` i `unique_id` bez zmian
- Test „timeout bez tracebacku” sprawdza log widoczny dla użytkownika (WARNING+); HA 2026.10 dopisuje pełny traceback tylko na poziomie DEBUG
### Dodane
- Testy: brak ostrzeżeń HA o przestarzałych wywołaniach, powiązanie modułów z urządzeniem pakietu

## 1.0.9 — 2026-10-22
### Dodane
- Pełna struktura repozytorium GitHub:
  - dokumentacja w `docs/`: instalacja, konfiguracja, parametry BMS, encje, dashboard, rozwiązywanie problemów
  - `examples/`: dashboard (z instrukcją dopasowania prefiksu encji) i przykładowe automatyzacje
  - testy w `tests/` na syntetycznych danych (fikcyjny BMS, bez danych z prawdziwej instalacji)
  - workflow: testy (Python 3.13 i 3.14), hassfest, HACS, wydanie paczki
  - szablony zgłoszeń błędów i propozycji, szablon pull request, dependabot
  - `CONTRIBUTING.md`: testy, zasady zmian, wydawanie wersji
### Poprawione
- Paczka wydania `linkbms.zip` ma pliki integracji w korzeniu archiwum — tak, jak wymaga HACS przy `zip_release`
- Kolejność kluczy w `manifest.json` zgodna z hassfest
- Przykład adresu w formularzu: `192.168.1.100`
- README: usunięty nieistniejący sensor „Active cell count”, poprawione wymagane karty dashboardu (button-card zamiast apexcharts-card)
### Zmienione
- `lovelace_dashboard.yaml` przeniesiony do `examples/`
- Integracja bez zmian funkcjonalnych; `entity_id` i `unique_id` bez zmian

## 1.0.8 — 2026-10-22
### Dodane
- Filtr szumu dla napięcia modułów — nowa opcja **Ignoruj zmiany napięcia modułów do (V)**, domyślnie 0,03 V
- Stały filtr dla encji diagnostycznych: VCC, PDU in/out (±0,1 V), WiFi RSSI (±2 dBm)
- Kategorie encji na stronie urządzenia:
  - **Konfiguracja:** 9 parametrów BMS i Reset BMS (ikona restartu)
  - **Diagnostyka:** WiFi RSSI, VCC, PDU in/out, limity CAN, liczniki (cykle, ogniwa, moduły), statusy stringów, Ethernet, chmura, temperatury płytek slave
- Na prawdziwych odczytach z BMS (spoczynek): napięcia modułów 135 → 0 zmian stanu; prąd, moc, SOC, napięcie pakietu bez zmian
### Uwaga
- Encje z kategorią nie pojawiają się w automatycznie generowanych dashboardach HA; ręczne karty (w tym `lovelace_dashboard.yaml`) działają bez zmian
- `entity_id` i `unique_id` bez zmian

## 1.0.7 — 2026-10-21
### Dodane
- Filtr szumu pomiaru w opcjach integracji (⋮ → Konfiguruj):
  - **Ignoruj zmiany napięcia ogniw do (mV)** — domyślnie 1 mV; dotyczy wszystkich ogniw, min/max ogniwa i delt (systemowej i w modułach)
  - **Ignoruj zmiany temperatury do (°C)** — domyślnie 0,1 °C; dotyczy temperatur ogniw, slave'ów i min/max
  - 0 = zapisuj każdą zmianę (zachowanie jak w 1.0.6)
- Na prawdziwych odczytach z BMS (spoczynek): ogniwa 868 → 0 zmian stanu, temperatury 58 → 0; prąd, moc, SOC bez zmian
### Uwaga
- Pokazywana wartość może różnić się od odczytu BMS najwyżej o wartość progu (np. 1 mV)

## 1.0.6 — 2026-10-19
### Zmienione
- Opis urządzeń w HA (BMS i wszystkie moduły): producent **ENIGMA**, model **LinkBMS HA Integration** (wcześniej LinkBMS / LinkBMS Master / LinkSlave)
- Nazwy urządzeń i encji bez zmian

## 1.0.5 — 2026-10-19
### Dodane
- Zmiana adresu BMS bez usuwania integracji (⋮ → Zmień konfigurację); sprawdza, czy pod nowym adresem jest ten sam BMS
- Diagnostyka (⋮ → Pobierz diagnostykę): surowe `/data.json` i `/config.json`, dane po przetworzeniu, stan kolejki zapisu
### Poprawione
- Ponowne dodanie tego samego BMS pokazywało „Nieznany błąd” zamiast „Urządzenie jest już skonfigurowane”
- Timeout przy dodawaniu integracji pokazywał „Nieznany błąd” zamiast „Nie można połączyć”
- Linki GitHub (`edwardusnigmus/ha-linkbms`) w `manifest.json` i README
### Zmienione
- Koordynator przechowywany w `entry.runtime_data` zamiast `hass.data` (obecny wzorzec HA)
- Minimalna wersja HA: 2025.1.0

## 1.0.4 — 2026-10-19
### Poprawione
- Przywrócone oryginalne ikony, polski `strings.json`, `hacs.json`, README, LICENSE i `lovelace_dashboard.yaml`
- Zweryfikowane względem ostatniej działającej wersji: te same 240 encji, identyczne `unique_id` i `entity_id`

## 1.0.3 — 2026-10-19
### Poprawione
- **Sensory nie ładowały się w 1.0.2** — błąd przy kluczach modułów `bat1-1` (`invalid literal for int()`); przywrócony oryginalny `sensor.py` i `binary_sensor.py`
- Przywrócone oryginalne `unique_id` encji (w tym przycisku Reset BMS) — wracają dotychczasowe encje i nazwy w dashboardzie
- Przywrócone poprawne zakresy parametrów: `Bstart` = napięcie startu balansowania (2,0–4,5 V), `dVB` = różnica napięć (0,005 V+), prądy z krokiem 0,1 A
- Interwał odczytu wpisany przy instalacji jest uwzględniany, gdy nie zmieniano opcji
- Test na prawdziwych odpowiedziach `/data.json` i `/config.json` z BMS

## 1.0.2 — 2026-10-19 (wycofana — nie ładowała sensorów)
### Poprawione
- Zmiana dwóch parametrów w odstępie < 4 s nie cofa już pierwszej zmiany — wspólna kolejka zapisu, jeden POST dla wszystkich zmian
- Przed zapisem pobierany jest świeży `/config.json` (zmiany z panelu web nie są nadpisywane)
- Timeout BMS obsługiwany przy odczycie i zapisie (brak tracebacków, brak „zawieszonych” wartości)
- Błąd walidacji parametrów widoczny w UI od razu po zmianie
- Nieudany zapis → powiadomienie „LinkBMS — błąd zapisu”, wartość wraca do stanu z BMS
- Po zapisie config odczytywany od razu; brak potwierdzenia przez BMS w 30 s → ostrzeżenie w logu
- Temperatura 0,0 °C nie jest już pokazywana jako brak danych
- Przycisk Reset BMS pokazuje błąd w UI, gdy BMS nie odpowiada
- `DataUpdateCoordinator` z `config_entry` (zgodność z nowymi wersjami HA)
### Dodane
- Polskie tłumaczenie (`translations/pl.json`)

## 1.0.1
### Poprawione
- Synchronizacja parametrów zmienianych w panelu web BMS (`/config.json` co 60 s)
- Opóźnienie zapisu 4 s — szybkie klikanie nie zapycha BMS
- Wartość nie wraca na chwilę do poprzedniej po zapisie z HA
- Blokujący odczyt `manifest.json` w event loop (HA 2026.10 / Python 3.14)

## 1.0.0
- Pierwsza wersja: sensory systemowe, moduły, ogniwa, temperatury, binary sensory, 9 parametrów konfiguracyjnych, Reset BMS, config flow
