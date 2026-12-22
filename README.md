# LinkBMS — integracja Home Assistant

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Release](https://img.shields.io/github/v/release/edwardusnigmus/ha-linkbms)](https://github.com/edwardusnigmus/ha-linkbms/releases)
[![Testy](https://github.com/edwardusnigmus/ha-linkbms/actions/workflows/tests.yml/badge.svg)](https://github.com/edwardusnigmus/ha-linkbms/actions/workflows/tests.yml)
[![Najnowszy HA](https://github.com/edwardusnigmus/ha-linkbms/actions/workflows/smoke-latest-ha.yml/badge.svg)](https://github.com/edwardusnigmus/ha-linkbms/actions/workflows/smoke-latest-ha.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-blue.svg)](https://www.home-assistant.io)
[![Licencja](https://img.shields.io/github/license/edwardusnigmus/ha-linkbms)](LICENSE)

Lokalna integracja systemu zarządzania baterią **LinkBMS** ([Schilder Electric](https://schilderelectric.nl)) z Home Assistant.
Pokazuje stan całego pakietu, każdego modułu i każdego ogniwa, pozwala zmieniać podstawowe parametry BMS i dba o to, żeby nie zapełniać bazy danych — bez chmury i bez edycji YAML.

> [!IMPORTANT]
> Integracja jest **nieoficjalna** i nie jest związana z Schilder Electric.
> Parametry zapisywane do BMS (napięcia odcięcia, prądy, zabezpieczenie nadprądowe) wpływają bezpośrednio na pracę i bezpieczeństwo baterii. Integracja sprawdza zakresy i zależności między parametrami, ale nie zastąpi wiedzy o Twoim pakiecie.

## Funkcje

- **Pakiet:** SOC, napięcie, prąd, moc, min/max/delta napięć ogniw (z nazwą ogniwa), temperatury, pojemność, status, styczniki
- **Moduły wykrywane automatycznie:** napięcie, każde ogniwo, delta ogniw, temperatury, balansowanie
- **Zapis 9 parametrów BMS** z walidacją jak w panelu WWW; zmiany z kilku pól idą jednym zapisem
- **Synchronizacja z panelem WWW:** zmiany zrobione w panelu pojawiają się w HA w ciągu minuty
- **Oszczędna dla bazy danych:**
  - filtr szumu pomiaru (ogniwa, moduły, temperatury, napięcia),
  - uśrednianie mocy i prądu ze skokami pokazywanymi od razu,
  - krótsza historia ogniw i modułów — statystyki długoterminowe zostają,
  - odporność na pojedyncze nieudane odczyty,
  - przy dużym pakiecie kilka razy mniej zapisów niż w 1.0.x
- **Zmiana adresu BMS** bez usuwania integracji · **plik diagnostyki** · **Reset BMS**
- Całkowicie lokalnie (`local_polling`), interwał 1–30 s

## Szybki start

1. **HACS** → ⋮ → **Niestandardowe repozytoria** → `https://github.com/edwardusnigmus/ha-linkbms`, typ **Integracja**
2. Wyszukaj **LinkBMS** → **Pobierz** → uruchom ponownie Home Assistant
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → LinkBMS**
4. Podaj adres BMS (`bms.local` lub IP, np. `192.168.1.100`)

Szczegóły: [Instalacja](docs/02-instalacja.md) · [Pierwsze kroki](docs/03-pierwsze-kroki.md)

## Podręcznik

| | |
|---|---|
| [1. Wprowadzenie](docs/01-wprowadzenie.md) | czym jest integracja, jak działa, czego nie robi |
| [2. Instalacja](docs/02-instalacja.md) | HACS, ręcznie, aktualizacja, usuwanie |
| [3. Pierwsze kroki](docs/03-pierwsze-kroki.md) | po instalacji, zalecane ustawienia, pierwszy dashboard |
| [4. Konfiguracja](docs/04-konfiguracja.md) | wszystkie opcje, zmiana adresu, diagnostyka |
| [5. Historia i baza danych](docs/05-historia-i-baza-danych.md) | ile zapisów, filtr szumu, uśrednianie, krótsza historia |
| [6. Parametry BMS](docs/06-parametry-bms.md) | zapisywalne parametry, walidacja, mechanizm zapisu |
| [7. Encje](docs/07-encje.md) | pełna lista encji, kategorie, encje domyślnie wyłączone |
| [8. Dashboard](docs/08-dashboard.md) | przykładowy dashboard i jego dopasowanie |
| [9. Automatyzacje](docs/09-automatyzacje.md) | powiadomienia, energia do panelu Energia |
| [10. Rozwiązywanie problemów](docs/10-rozwiazywanie-problemow.md) | problemy, logi debug, zgłaszanie błędów |
| [11. Pytania i odpowiedzi](docs/11-faq.md) | krótkie odpowiedzi |
| [12. Słownik](docs/12-slownik.md) | pojęcia |

Przykłady: [dashboard](examples/lovelace_dashboard.yaml) · [automatyzacje](examples/automations.yaml)

## Wymagania

- Home Assistant **2025.1** lub nowszy (ikona integracji od 2026.3)
- LinkBMS w tej samej sieci co HA, dostępny po HTTP (`/data.json`, `/config.json`)

## Pomoc i rozwój

- Błędy i propozycje: [Issues](https://github.com/edwardusnigmus/ha-linkbms/issues/new/choose) — do zgłoszenia błędu dołącz plik diagnostyki
- Zmiany: [CHANGELOG.md](CHANGELOG.md) · Plany: [TODO.md](TODO.md)
- Rozwój, testy, wydawanie wersji: [CONTRIBUTING.md](CONTRIBUTING.md) · Bezpieczeństwo: [SECURITY.md](SECURITY.md)

## Licencja

[MIT](LICENSE)
