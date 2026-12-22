# Podręcznik LinkBMS dla Home Assistant

Dokumentacja integracji **LinkBMS** — od pierwszej instalacji po zmianę parametrów baterii i dbanie o rozmiar bazy danych.

## Dla użytkownika

| Rozdział | O czym |
|---|---|
| [1. Wprowadzenie](01-wprowadzenie.md) | czym jest integracja, jak działa, co potrafi, czego nie robi |
| [2. Instalacja](02-instalacja.md) | wymagania, HACS, instalacja ręczna, aktualizacja, usuwanie |
| [3. Pierwsze kroki](03-pierwsze-kroki.md) | co pojawia się po instalacji, zalecane ustawienia, pierwszy dashboard |
| [4. Konfiguracja](04-konfiguracja.md) | wszystkie opcje integracji, zmiana adresu BMS, diagnostyka |
| [5. Historia i baza danych](05-historia-i-baza-danych.md) | ile zapisów robi integracja, filtr szumu, uśrednianie, krótsza historia ogniw |
| [6. Parametry BMS](06-parametry-bms.md) | 9 zapisywalnych parametrów, walidacja, jak działa zapis, Reset BMS |
| [7. Encje](07-encje.md) | pełna lista encji, kategorie, encje domyślnie wyłączone, `entity_id` |
| [8. Dashboard](08-dashboard.md) | przykładowy dashboard i dopasowanie go do własnego pakietu |
| [9. Automatyzacje](09-automatyzacje.md) | gotowe powiadomienia i własne pomysły |
| [10. Rozwiązywanie problemów](10-rozwiazywanie-problemow.md) | najczęstsze problemy, logi, zgłaszanie błędów |
| [11. Pytania i odpowiedzi](11-faq.md) | krótkie odpowiedzi na częste pytania |
| [12. Słownik](12-slownik.md) | pojęcia: SOC, moduł, string, delta, balansowanie, histereza… |

## Dla rozwijających integrację

- [CONTRIBUTING.md](../CONTRIBUTING.md) — struktura kodu, testy, zasady zmian, wydawanie wersji
- [CHANGELOG.md](../CHANGELOG.md) — historia zmian
- [TODO.md](../TODO.md) — plany

## Pliki przykładowe

- [`examples/lovelace_dashboard.yaml`](../examples/lovelace_dashboard.yaml) — dashboard (przegląd, moduły, konfiguracja)
- [`examples/automations.yaml`](../examples/automations.yaml) — przykładowe automatyzacje
