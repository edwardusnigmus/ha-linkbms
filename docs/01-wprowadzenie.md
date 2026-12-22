# 1. Wprowadzenie

## Czym jest LinkBMS

**LinkBMS** to system zarządzania baterią (BMS) firmy Schilder Electric dla magazynów energii złożonych z wielu modułów. Główny sterownik (master) zbiera dane z modułów (slave'ów) — napięcia każdego ogniwa, temperatury, stan balansowania — i steruje stycznikami oraz komunikacją z inwerterem (CAN).

BMS ma własny panel WWW, dostępny pod adresem urządzenia w sieci lokalnej. Panel pokazuje bieżące dane i pozwala zmieniać ustawienia, ale nie zapisuje historii i nie łączy się z resztą domu.

## Co robi integracja

Integracja **LinkBMS dla Home Assistant** przenosi dane BMS do Home Assistant (HA):

- **odczyt** — stan całego pakietu, każdego modułu i każdego ogniwa jako encje HA: wykresy, historia, statystyki, dashboardy,
- **zapis** — 9 podstawowych parametrów BMS (napięcia odcięcia, prądy, zabezpieczenie nadprądowe, balansowanie) jako suwaki/pola w HA, z tą samą walidacją co w panelu WWW,
- **automatyzacje** — powiadomienia (np. o dużej różnicy napięć ogniw albo otwartych stycznikach), reakcje na stan baterii,
- **dbanie o bazę danych** — filtr szumu pomiaru, uśrednianie mocy i prądu, krótsza historia ogniw.

Integracja działa **wyłącznie lokalnie**: Home Assistant odpytuje BMS po HTTP w Twojej sieci. Chmura producenta i internet nie są potrzebne.

> [!IMPORTANT]
> Integracja jest **nieoficjalna** — nie jest tworzona ani wspierana przez Schilder Electric.

## Jak to działa

```
                 co 1–30 s: GET /data.json        (pomiary)
 ┌───────────┐   co 60 s:   GET /config.json      (ustawienia)    ┌──────────────────┐
 │  LinkBMS  │ ◄──────────────────────────────────────────────────│  Home Assistant  │
 │  (master) │   po zmianie w HA: POST /config    (zapis)         │  + integracja    │
 └─────┬─────┘                                                    └────────┬─────────┘
       │ magistrala BMS                                                    │
 ┌─────┴──────────────┐                                     encje, historia, statystyki,
 │ moduły bat1-1 …    │                                     dashboard, automatyzacje
 │ (ogniwa, czujniki) │
 └────────────────────┘
```

1. **Odczyt pomiarów.** Co ustawiony interwał (domyślnie 10 s) integracja pobiera `/data.json` — ten sam plik, z którego korzysta panel WWW BMS.
2. **Przetwarzanie.** Wartości są zaokrąglane, filtrowane (szum pomiaru nie zmienia stanu encji), moc i prąd są uśredniane.
3. **Encje.** Każda wartość to encja HA przypisana do urządzenia: **LinkBMS &lt;ID&gt;** (cały pakiet) albo **LinkBMS batX-Y** (moduł).
4. **Odczyt ustawień.** Co 60 s integracja pobiera `/config.json`, żeby zmiany zrobione w panelu WWW były widoczne w HA.
5. **Zapis ustawień.** Zmiana parametru w HA czeka 4 s (na kolejne zmiany), jest sprawdzana i wysyłana do BMS jednym zapisem.

## Urządzenia w Home Assistant

| Urządzenie | Co zawiera |
|---|---|
| **LinkBMS &lt;ID&gt;** (np. `LinkBMS A1B2C3`) | cały pakiet: SOC, napięcie, prąd, moc, min/max ogniw, temperatury, status, styczniki, parametry BMS, Reset |
| **LinkBMS bat1-1**, **bat1-2**, … | każdy moduł: napięcie, napięcie każdego ogniwa, delta ogniw, temperatury, balansowanie |

Moduły są podpięte pod urządzenie pakietu (na stronie urządzenia widać je jako „połączone przez”).
Nazwa `batX-Y` pochodzi z BMS: `X` to numer stringu (gałęzi szeregowej), `Y` — numer modułu w stringu.

## Czego integracja nie robi

- **Nie zastępuje BMS.** Zabezpieczenia (odcięcie przy przepięciu, podnapięciu, temperaturze) realizuje sam BMS — niezależnie od tego, czy HA działa.
- **Nie steruje inwerterem.** Limity ładowania/rozładowania BMS wysyła do inwertera po CAN; integracja je tylko pokazuje.
- **Nie zmienia wszystkich ustawień BMS.** Dostępne są parametry najczęściej zmieniane w pracy; konfiguracja pakietu (liczba modułów, typ ogniw, czujniki temperatury, CAN) zostaje w panelu WWW.
- **Nie działa przez chmurę.** HA musi mieć dostęp do BMS w sieci lokalnej.

## Bezpieczeństwo

Parametry zapisywane do BMS decydują o tym, kiedy bateria przestaje się ładować i rozładowywać oraz jaki prąd jest dopuszczalny. Integracja sprawdza zakresy i zależności między parametrami (tak jak panel WWW), ale nie zna specyfikacji Twoich ogniw. Zmieniaj parametry tylko wtedy, gdy wiesz, jakie wartości są właściwe dla Twojego pakietu.

Dalej: [2. Instalacja](02-instalacja.md)
