# 2. Instalacja

## Wymagania

- **Home Assistant 2025.1** lub nowszy (ikona integracji wyświetla się od HA 2026.3; w starszych wersjach — ikona zastępcza).
- **LinkBMS w tej samej sieci** co Home Assistant (albo routing między sieciami/VLAN-ami przepuszczający HTTP do BMS).
- **Stały adres BMS** — najlepiej rezerwacja DHCP w routerze. Nazwa `bms.local` (mDNS) działa nie w każdej instalacji HA; adres IP działa zawsze.

**Sprawdzenie przed instalacją:** otwórz w przeglądarce `http://<adres-bms>/data.json`. Powinien pojawić się tekst JSON z danymi baterii (`"SOC"`, `"PTV"`, `"bat1-1"` …). Jeśli strona się nie otwiera, integracja też nie połączy się z BMS.

## Instalacja przez HACS (zalecana)

[HACS](https://hacs.xyz) to sklep z dodatkami do Home Assistant; dzięki niemu aktualizacje integracji pojawiają się w HA same.

1. W Home Assistant otwórz **HACS**.
2. **⋮** (prawy górny róg) → **Niestandardowe repozytoria**.
3. Repozytorium: `https://github.com/edwardusnigmus/ha-linkbms`, typ: **Integracja** → **Dodaj**.
4. Wyszukaj **LinkBMS** → **Pobierz** → wybierz najnowszą wersję → **Pobierz**.
5. Uruchom ponownie Home Assistant: **Ustawienia → System → ⏻ → Uruchom ponownie Home Assistant**.

## Instalacja ręczna

1. Pobierz `linkbms.zip` z najnowszego [wydania](https://github.com/edwardusnigmus/ha-linkbms/releases).
2. Utwórz katalog `/config/custom_components/linkbms/` i rozpakuj do niego zawartość archiwum.
   W katalogu mają się znaleźć **bezpośrednio** pliki `manifest.json`, `__init__.py` itd. (a nie kolejny podkatalog).
3. Uruchom ponownie Home Assistant.

Struktura po instalacji:

```
/config/custom_components/linkbms/
├── __init__.py
├── manifest.json
├── coordinator.py
├── sensor.py
├── …
├── brand/
└── translations/
```

Do kopiowania plików przydadzą się dodatki HA: **Samba share**, **Studio Code Server** albo **Terminal & SSH**.

## Dodanie integracji

1. **Ustawienia → Urządzenia i usługi → + Dodaj integrację** → wyszukaj **LinkBMS**.
2. **Adres hosta** — `bms.local` albo IP, np. `192.168.1.100`.
3. **Interwał odczytu** — 1–30 s, domyślnie 10 s (patrz [Konfiguracja](04-konfiguracja.md#interwał-odczytu)).
4. **Zatwierdź.** Integracja łączy się z BMS, odczytuje jego ID i tworzy urządzenia i encje.

Ten sam BMS można dodać tylko raz — rozpoznawany jest po ID urządzenia, nie po adresie.

Co dalej: [3. Pierwsze kroki](03-pierwsze-kroki.md).

## Aktualizacja

- **HACS:** HACS pokaże dostępną aktualizację → **Aktualizuj** → uruchom ponownie HA.
- **Ręcznie:** podmień zawartość `/config/custom_components/linkbms/` i uruchom ponownie HA.

Przed aktualizacją przejrzyj [CHANGELOG.md](../CHANGELOG.md).

- **Wersje 1.x** nie zmieniają `entity_id` ani `unique_id` istniejących encji — dashboardy, automatyzacje i historia działają dalej.
- **Ustawienia zapisane w opcjach** zostają przy aktualizacji. Jeśli choć raz zapisano okno **Konfiguruj**, zapamiętane są wszystkie wartości widoczne wtedy w formularzu — zmiana wartości domyślnych w nowej wersji ich nie zmienia. Opcje dodane w nowej wersji startują z wartością domyślną.
- **Encje domyślnie wyłączone** (od 1.1.0) dotyczą tylko nowych instalacji — w istniejącej instalacji encje zostają włączone. Jak je wyłączyć ręcznie: [Encje](07-encje.md#encje-domyślnie-wyłączone).

## Usuwanie

1. **Ustawienia → Urządzenia i usługi → LinkBMS → ⋮ → Usuń**.
2. W HACS: **LinkBMS → ⋮ → Usuń** (albo usuń katalog `/config/custom_components/linkbms/`).
3. Uruchom ponownie Home Assistant.

Historia encji zostaje w bazie HA do czasu jej automatycznego usunięcia (domyślnie po 10 dniach); statystyki długoterminowe zostają, dopóki ich nie usuniesz w **Narzędziach deweloperskich → Statystyki**.
