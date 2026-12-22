# 3. Pierwsze kroki

## Co pojawia się po instalacji

**Ustawienia → Urządzenia i usługi → LinkBMS** pokazuje:

- urządzenie **LinkBMS &lt;ID&gt;** — cały pakiet,
- urządzenia **LinkBMS bat1-1, bat1-2, …** — po jednym na moduł.

Na stronie urządzenia pakietu encje są w trzech grupach:

| Grupa | Co w niej jest |
|---|---|
| **Czujniki** | stan baterii: SOC, napięcie, prąd, moc, min/max ogniw, temperatury, status, styczniki |
| **Konfiguracja** | 9 parametrów BMS i przycisk Reset BMS |
| **Diagnostyka** | statusy stringów, liczniki, łączność; część encji domyślnie wyłączona |

Pełna lista: [7. Encje](07-encje.md).

## Szybkie sprawdzenie

1. **SOC i napięcie** na urządzeniu pakietu zgadzają się z panelem WWW BMS.
2. **Liczba modułów** (urządzeń `batX-Y`) zgadza się z Twoim pakietem.
3. **Moduł** — otwórz jeden: napięcia ogniw (np. 16 encji „Cell N voltage”) i temperatury mają sensowne wartości.

Jeśli brakuje modułu, który przy starcie nie odpowiadał: **⋮ → Załaduj ponownie** na integracji.

## Zalecane ustawienia

**LinkBMS → Konfiguruj.** Wartości domyślne pasują do typowego pakietu LiFePO4 i są dobrane tak, żeby integracja nie zapełniała bazy danych:

| Opcja | Domyślnie | Kiedy zmienić |
|---|---|---|
| Interwał odczytu | 10 s | 5 s, jeśli automatyzacje mają szybciej reagować na stan baterii |
| Okno uśredniania mocy i prądu | 30 s | 0, jeśli potrzebujesz każdego odczytu (np. do analizy) |
| Ignoruj zmiany napięcia ogniw | 2 mV | 3–5 mV, jeśli baza nadal rośnie za szybko |
| Ignoruj zmiany napięcia modułów | 0,05 V | |
| Ignoruj zmiany temperatury | 0,1 °C | |
| Historia napięć ogniw | 1 dzień | więcej, jeśli analizujesz ogniwa na wykresach z kilku dni |
| Historia encji modułów | 0 (pełna) | 1–3 dni przy dużym pakiecie |

Wyjaśnienie wszystkich opcji: [4. Konfiguracja](04-konfiguracja.md). Dlaczego te wartości: [5. Historia i baza danych](05-historia-i-baza-danych.md).

## Pierwszy dashboard

Najprościej: gotowy dashboard z [`examples/lovelace_dashboard.yaml`](../examples/lovelace_dashboard.yaml) — przegląd pakietu, siatka napięć ogniw każdego modułu i parametry BMS. Instalacja i dopasowanie: [8. Dashboard](08-dashboard.md).

Bez dodatkowych kart można też zbudować widok z wbudowanych kart HA:

- **Kafelek** (tile) — SOC, moc, status,
- **Miernik** (gauge) — SOC z zakresem 0–100 %,
- **Wykres historii** — moc i prąd z ostatniej doby,
- **Wykres statystyk** — min/max ogniw z ostatniego miesiąca (działa także przy krótkiej historii ogniw — korzysta ze statystyk długoterminowych).

## Powiadomienia

Gotowe automatyzacje (różnica napięć ogniw, wysokie napięcie ogniwa, niski SOC, otwarte styczniki, brak komunikacji): [9. Automatyzacje](09-automatyzacje.md).

## Zmiana parametrów BMS

Parametry są w grupie **Konfiguracja** urządzenia pakietu. Przed pierwszą zmianą przeczytaj [6. Parametry BMS](06-parametry-bms.md) — zmiana działa na prawdziwy BMS i wpływa na pracę baterii.
