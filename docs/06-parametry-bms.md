# 6. Parametry BMS

Integracja udostępnia 9 parametrów BMS jako encje `number` w grupie **Konfiguracja** urządzenia pakietu (LinkBMS &lt;ID&gt;).
Te same parametry można zmieniać w panelu web BMS — obie strony są synchronizowane.

> [!WARNING]
> Te parametry decydują, kiedy BMS przerywa ładowanie i rozładowanie oraz jaki prąd dopuszcza.
> Złe wartości mogą prowadzić do przeładowania lub głębokiego rozładowania ogniw. Ustaw je zgodnie ze specyfikacją swoich ogniw.

## Lista parametrów

| Encja (nazwa w HA) | Pole BMS | Znaczenie | Zakres | Krok |
|---|---|---|---|---|
| Cell charge disable voltage (SOC 100%) | `chargeV` | napięcie ogniwa, przy którym BMS **wyłącza** ładowanie | 3,00–4,25 V | 0,01 V |
| Cell charge enable voltage | `chargeVen` | napięcie ogniwa, poniżej którego ładowanie jest **ponownie dozwolone** | 3,00–4,25 V | 0,01 V |
| Cell discharge disable voltage (SOC 0%) | `dischV` | napięcie ogniwa, przy którym BMS **wyłącza** rozładowanie | 2,20–4,20 V | 0,01 V |
| Cell discharge enable voltage | `dischVen` | napięcie ogniwa, powyżej którego rozładowanie jest **ponownie dozwolone** | 2,20–4,20 V | 0,01 V |
| Max charge current | `chargeCurr` | maksymalny prąd ładowania (limit przekazywany do inwertera) | 0–50 A | 0,1 A |
| Max discharge current | `dischCurr` | maksymalny prąd rozładowania | 0–50 A | 0,1 A |
| Overcurrent protection | `OCP` | próg zabezpieczenia nadprądowego | 0–60 A | 0,1 A |
| Balance start cell voltage | `Bstart` | napięcie ogniwa, od którego zaczyna się balansowanie | 2,00–4,50 V | 0,01 V |
| Balance cell voltage difference | `dVB` | różnica napięć ogniw, od której BMS zaczyna balansować | 0,005–4,5 V | 0,001 V |

Pary `chargeV`/`chargeVen` i `dischV`/`dischVen` tworzą histerezę: po odcięciu BMS nie włącza ponownie ładowania (rozładowania), dopóki napięcie nie wróci za próg „enable”.

## Walidacja

Integracja stosuje te same reguły co panel web BMS. Wartość łamiąca którąkolwiek z nich jest odrzucana **od razu**, z komunikatem w HA — nic nie jest wysyłane do BMS.

| Reguła | Dlaczego |
|---|---|
| `chargeV` > `chargeVen` | histereza ładowania |
| `dischV` < `dischVen` | histereza rozładowania |
| `dischV` < `chargeV` | odcięcie rozładowania poniżej odcięcia ładowania |
| `dischVen` < `chargeV` | |
| `chargeVen` > `dischV` | |
| `OCP` ≥ max(`chargeCurr`, `dischCurr`) + 5 A | zabezpieczenie nadprądowe co najmniej 5 A nad prądami pracy |

Każda wartość musi też być liczbą z zakresu podanego w tabeli parametrów. Wynik szablonu `nan` (np. z sensora bez poprawnego odczytu) jest odrzucany z błędem akcji. Zakres i reguły są sprawdzane dwa razy: przy zmianie i tuż przed wysłaniem do BMS.

Gdy zmieniasz kilka zależnych parametrów naraz (np. podnosisz oba napięcia ładowania), integracja sprawdza je **łącznie** — z uwzględnieniem wszystkich zmian czekających na zapis. Jeśli pojedyncza zmiana zostanie odrzucona, zmień najpierw parametr, który „robi miejsce” (np. przy podnoszeniu: najpierw `chargeV`, potem `chargeVen`).

## Jak działa zapis

Panel web BMS zapisuje zawsze **całą** konfigurację naraz i integracja robi tak samo. Szybkie kolejne zapisy mogą przeciążyć BMS, dlatego:

1. Zmieniona wartość pojawia się w HA od razu, ale **nie jest jeszcze wysłana**.
2. Każda kolejna zmiana (dowolnego z 9 parametrów) przesuwa wysyłkę o **4 s**.
3. 4 s po ostatniej zmianie integracja:
   - pobiera aktualny `/config.json` z BMS (żeby nie nadpisać zmian zrobionych w międzyczasie w panelu web),
   - sprawdza po ID, czy to ten sam BMS,
   - sprawdza, czy zmienianych pól nie zmieniono w międzyczasie w panelu web,
   - podmienia w nim zmienione pola,
   - sprawdza walidację,
   - wysyła **jeden** zapis ze wszystkimi zmianami.
4. Po zapisie konfiguracja jest odczytywana od razu i co **3 s**, aż BMS potwierdzi wartości.
   - Do czasu potwierdzenia HA pokazuje zapisaną wartość (nie „przeskakuje” na starą).
   - Jeśli po **30 s** BMS nadal podaje inną wartość (albo wcześniej poda jeszcze inną niż stara i wysłana), HA wraca do wartości z BMS i pokazuje powiadomienie **„LinkBMS — błąd zapisu”** z obiema wartościami.
   - Jeśli BMS nie odpowiada na odczyt, pojawia się powiadomienie **„LinkBMS — zapis niepotwierdzony”**. Wynik rozstrzyga pierwszy udany odczyt.
5. Brak odpowiedzi na sam zapis nie jest traktowany jako błąd: BMS mógł zapisać wartości, więc integracja sprawdza to jak w punkcie 4.
6. Gdy zapisu nie da się wysłać (brak połączenia, reguła walidacji, inny BMS) albo BMS odpowie błędem, pojawia się powiadomienie **„LinkBMS — błąd zapisu”**, a HA pokazuje wartości z BMS.

## Zmiany z panelu web BMS

Integracja odczytuje konfigurację co 60 s — zmiana zrobiona w panelu web pojawi się w HA najpóźniej po minucie.

Gdy parametry są zmieniane w panelu i w HA niemal jednocześnie:

| Sytuacja | Wynik |
|---|---|
| W panelu zmieniono **inny** parametr | obie zmiany zostają |
| W panelu zmieniono **ten sam** parametr, zanim HA wysłał swoją zmianę | zapis z HA jest wstrzymany (także pozostałe zmiany z tej samej kolejki), powiadomienie **„LinkBMS — parametr zmieniony w panelu WWW”** podaje obie wartości |
| Panel zapisał konfigurację dokładnie między odczytem a zapisem z HA (zwykle ułamek sekundy) | wygrywa zapis z HA — BMS nie ma mechanizmu, który pozwoliłby to wykryć |

Panel web też wysyła całą konfigurację. Strona panelu otwarta przed zmianą z HA może po zapisaniu przywrócić stare wartości, więc przed zmianą w panelu odśwież ją.

## Reset BMS

Przycisk **Reset BMS** (kategoria Konfiguracja) wysyła do BMS komendę restartu — tę samą co przycisk w panelu web. Na czas restartu encje mogą być niedostępne, a BMS może rozłączyć styczniki — najlepiej resetować bez ładowania i większego obciążenia.

Przed wysłaniem komendy integracja sprawdza ID urządzenia. Jeśli BMS nie odpowiada albo pod adresem jest inny BMS, Reset nie jest wysyłany, a akcja kończy się błędem.

- **Trwa zapis parametrów** — Reset czeka na jego koniec.
- **Zmiana parametru czeka na wysłanie (4 s)** — Reset kończy się błędem; ponów za kilka sekund.
- **BMS nie odpowiedział na Reset** — to nie jest błąd: restartujący się BMS może zerwać połączenie. W logu jest ostrzeżenie `reset command sent, no answer`.

Przycisk na stronie urządzenia i w zwykłym wierszu karty działa **od razu, bez pytania**. Wiersz z potwierdzeniem (jest też w [przykładowym dashboardzie](08-dashboard.md)):

```yaml
type: entities
entities:
  - type: button
    entity: button.linkbms_reset_bms
    name: Reset BMS
    icon: mdi:restart
    action_name: Resetuj
    tap_action:
      action: perform-action
      perform_action: button.press
      target:
        entity_id: button.linkbms_reset_bms
      confirmation:
        text: Zrestartować BMS?
```

## Zmiana parametrów w automatyzacji

Parametry to zwykłe encje `number`, więc można je zmieniać akcją `number.set_value`, np. sezonowo:

```yaml
action: number.set_value
target:
  entity_id: number.linkbms_cell_charge_disable_voltage_soc_100   # dopasuj do swojego entity_id
data:
  value: 3.45
```

Kilka zmian wywołanych jedna po drugiej trafia do BMS jednym zapisem (wspólne opóźnienie 4 s). Kolejność ma znaczenie przy zależnych parametrach — patrz [Walidacja](#walidacja).
