# 9. Automatyzacje

W repozytorium jest plik [`examples/automations.yaml`](../examples/automations.yaml) z gotowymi automatyzacjami.

| Automatyzacja | Kiedy powiadamia |
|---|---|
| Duża różnica napięć ogniw | delta ogniw pakietu > 50 mV przez 10 minut — z nazwą najniższego i najwyższego ogniwa |
| Wysokie napięcie ogniwa | najwyższe ogniwo > 3,55 V przez minutę |
| Niski SOC | SOC < 15 % |
| Styczniki otwarte | styczniki otwarte od minuty |
| Zmiana statusu | status BMS inny niż `RUNNING` |
| Brak komunikacji | BMS nie odpowiada od 10 minut |

Progi w przykładach są dla ogniw **LiFePO4** — dopasuj je do swojej chemii i pakietu.

## Jak dodać

Po jednej automatyzacji:

1. **Ustawienia → Automatyzacje i sceny → + Utwórz automatyzację → Utwórz nową**.
2. **⋮ → Edytuj w YAML**.
3. Wklej jedną automatyzację z pliku (bez myślnika `- ` na początku pierwszej linii i bez wcięcia o 2 spacje) → **Zapisz**.

Przed zapisaniem zmień:

- **`linkbms_a1b2c3_`** — na prefiks swoich encji pakietu (sprawdź: **Ustawienia → Urządzenia i usługi → Encje**, szukaj `state_of_charge`),
- **`notify.notify`** — na swoją usługę powiadomień, np. `notify.mobile_app_moj_telefon`.

## Pomysły na własne automatyzacje

- **Najsłabsze ogniwo** — atrybut `ogniwo` encji *Cell voltage min* w treści powiadomienia:
  ```yaml
  message: "Najniższe ogniwo: {{ state_attr('sensor.linkbms_a1b2c3_cell_voltage_min', 'ogniwo') }}"
  ```
- **Sezonowe napięcie ładowania** — zmiana parametru BMS akcją `number.set_value` (patrz [Parametry BMS](06-parametry-bms.md#zmiana-parametrów-w-automatyzacji)).
- **Raport dzienny** — o stałej godzinie: SOC, min/max ogniw, delta, temperatury.
- **Temperatura** — powiadomienie przy *Temperature max* powyżej progu, np. 40 °C.

## Moc i prąd w automatyzacjach

Od wersji 1.1.0 moc i prąd są uśredniane (domyślnie 30 s), a skoki powyżej 300 W / 1 A przechodzą od razu. Wyzwalacze typu „moc powyżej X przez 2 minuty” działają bez zmian. Jeśli automatyzacja wymaga każdego pojedynczego odczytu, ustaw **Okno uśredniania mocy i prądu** na 0 ([Konfiguracja](04-konfiguracja.md#okno-uśredniania-mocy-i-prądu)).

## Energia do panelu Energia

BMS nie dostarcza liczników energii w kWh (liczniki *Energy in/out* są w Ah i zwykle pokazują 0). Energię „do baterii” i „z baterii” można policzyć z mocy:

1. **Ustawienia → Urządzenia i usługi → Pomocnicy → + Utwórz pomocnika → Szablon → Czujnik**: dwie encje z mocy — dodatnia część (ładowanie) i ujemna (rozładowanie, jako wartość dodatnia), w W.
2. Dla każdej: **Pomocnik → Całka Riemanna**, metoda **lewa** (left), jednostka **k**, czas **h** → energia w kWh.
3. **Ustawienia → Panele → Energia → Magazyn energii** → wskaż obie encje kWh.

Przykład czujnika szablonu (ładowanie):

```yaml
{{ [states('sensor.linkbms_a1b2c3_power') | float(0), 0] | max }}
```

i rozładowania:

```yaml
{{ [-(states('sensor.linkbms_a1b2c3_power') | float(0)), 0] | max }}
```

Uśrednianie mocy nie psuje tego wyliczenia — różnica względem liczenia z każdego odczytu to poniżej 1 %.
