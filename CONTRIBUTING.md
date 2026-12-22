# Rozwój integracji

Dziękujemy za chęć pomocy. Zgłoszenia błędów, propozycje i pull requesty są mile widziane — także poprawki dokumentacji.

## Jak pomóc

- **Błąd** — [zgłoszenie](https://github.com/edwardusnigmus/ha-linkbms/issues/new/choose) z plikiem diagnostyki.
- **Pomysł** — propozycja funkcji; jeśli dotyczy nowych danych z BMS, podaj pola z `/data.json` lub `/config.json`.
- **Kod** — fork → gałąź → zmiany z testami → pull request do `main`. Szablon PR zawiera listę kontrolną.
- **Dokumentacja** — rozdziały w `docs/` są po polsku; zmiana opcji lub encji wymaga aktualizacji odpowiedniego rozdziału.

## Struktura repozytorium

```
custom_components/linkbms/   integracja (to trafia do HA)
  __init__.py                instalacja, opcje, przeładowanie
  coordinator.py             odczyt /data.json i /config.json, kolejka zapisu, walidacja
  sensor.py                  sensory pakietu i modułów, filtr szumu
  binary_sensor.py           łączność, styczniki, balansowanie
  number.py                  9 parametrów BMS
  button.py                  Reset BMS
  config_flow.py             dodawanie, zmiana adresu, opcje
  diagnostics.py             plik diagnostyki
  history.py                 krótsza historia ogniw/modułów (recorder.purge_entities)
  const.py                   stałe, zakresy parametrów
  brand/                     ikona i logo (HA 2026.3+)
  translations/              en.json, pl.json
scripts/smoke_real_ha.py     test dymny na prawdziwym, najnowszym HA (patrz niżej)
docs/                        podręcznik użytkownika (PL), spis: docs/README.md
examples/                    dashboard, automatyzacje
tests/                       testy (pytest) + syntetyczne dane BMS w tests/fixtures/
.github/workflows/           hassfest, HACS, testy, wydanie
```

## Testy

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements_test.txt
python -m pytest
```

Jeśli wszystkie testy kończą się błędem `habluetooth.util … recover_adapter`, zainstaluj wersję wymaganą przez HA:

```bash
pip install habluetooth -c "$(python -c 'import homeassistant, os; print(os.path.join(os.path.dirname(homeassistant.__file__), "package_constraints.txt"))')"
```

Dane w `tests/fixtures/` są **syntetyczne** (fikcyjny BMS `A1B2C3`, 4 moduły po 16 ogniw): struktura kluczy jak w firmware LinkBMS, wartości wygenerowane. Nie dodawaj do repozytorium danych z prawdziwej instalacji.

Testy uruchamiają się automatycznie na GitHubie przy każdym push i pull request (Python 3.13 i 3.14).

### Test na najnowszym Home Assistant

Pakiet `pytest-homeassistant-custom-component` bywa o 1–2 wersje HA w tyle, więc testy pytest nie widzą zmian z najnowszego HA. Skrypt `scripts/smoke_real_ha.py` uruchamia zainstalowany Home Assistant tak jak `hass -c`, z integracją i udawanym BMS (dane z `tests/fixtures/`), i kończy się błędem przy każdym ostrzeżeniu dotyczącym `linkbms`:

```bash
python3.14 -m venv .venv-ha && source .venv-ha/bin/activate
pip install homeassistant
pip install $(python -c "import json, os, homeassistant.components.frontend as f; print(' '.join(json.load(open(os.path.join(os.path.dirname(f.__file__), 'manifest.json')))['requirements']))")
python scripts/smoke_real_ha.py . /tmp/linkbms-smoke
```

Na GitHubie robi to workflow **Test na najnowszym HA** — przy każdym push i raz w tygodniu.

## Zasady zmian

- `unique_id` istniejących encji **nie może się zmienić** — inaczej użytkownicy dostaną nowe encje, a dashboardy i historia przestaną działać. Każda taka zmiana to wersja MAJOR i wpis w CHANGELOG.
- Nowe pola z BMS: najpierw sprawdź je w pliku diagnostyki (`/data.json` i `/config.json`, bez adresu i ID).
- Teksty widoczne w UI: zawsze w `translations/en.json`, `translations/pl.json` i `strings.json` (kopia polskiej wersji).
- Nowe encje, które często się zmieniają, potrzebują filtra szumu albo uśredniania — zobacz `_SYSTEM_DEADBAND` w `sensor.py` i rozdział [Historia i baza danych](docs/05-historia-i-baza-danych.md).
- Rzadko potrzebne encje: `entity_registry_enabled_default = False` (dotyczy tylko nowych instalacji).
- Zmiana opcji lub encji = aktualizacja `docs/04-konfiguracja.md` lub `docs/07-encje.md`.

## Wersje

`MAJOR.MINOR.PATCH`, opis w [CHANGELOG.md](CHANGELOG.md):

- **PATCH** (1.0.x) — poprawki, bez zmian w encjach,
- **MINOR** (1.x.0) — nowe funkcje i encje, zgodne wstecz,
- **MAJOR** (x.0.0) — zmiany łamiące zgodność.

## Wydanie nowej wersji

1. Zmień `version` w `custom_components/linkbms/manifest.json`, np. `1.0.10`.
2. Dopisz sekcję w `CHANGELOG.md`.
3. Commit + push do `main`; sprawdź, że workflow **Testy**, **hassfest** i **HACS** są zielone.
4. GitHub → **Releases → Draft a new release** → tag `v1.0.10` (z `v`, ta sama liczba co w manifest) → opis z CHANGELOG → **Publish**.
5. Workflow **Wydanie** sprawdzi zgodność tagu z manifestem, zbuduje `linkbms.zip` i dołączy go do release. HACS pokaże aktualizację użytkownikom.

Jeśli tag nie zgadza się z wersją w `manifest.json`, workflow zakończy się błędem i paczka nie zostanie zbudowana — popraw manifest, usuń release i tag, wydaj ponownie.
