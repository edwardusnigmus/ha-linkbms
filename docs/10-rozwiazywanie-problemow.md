# 10. Rozwiązywanie problemów

## Nie można połączyć się z BMS przy dodawaniu integracji

- Sprawdź w przeglądarce: `http://<adres-bms>/data.json` musi zwrócić JSON.
- Nazwa `bms.local` (mDNS) nie zawsze działa w HA uruchomionym w Dockerze/VM — użyj adresu IP.
- BMS i HA muszą być w tej samej sieci (albo routing między sieciami/VLAN-ami musi przepuszczać HTTP do BMS).

## „Urządzenie jest już skonfigurowane”

Ten BMS (rozpoznawany po ID) jest już dodany. Zmiana adresu: **⋮ → Zmień konfigurację** — patrz [Konfiguracja](04-konfiguracja.md#zmiana-adresu-bms).

## Powiadomienie „LinkBMS — inne urządzenie”

Pod adresem zapisanym w integracji odpowiada LinkBMS o innym ID, np. po zmianie adresów w routerze albo gdy dwa BMS mają tę samą nazwę `bms.local`. Encje są niedostępne, a zapis parametrów i Reset wstrzymane.

1. Sprawdź adres właściwego BMS: `http://<adres-bms>/data.json`, pole `id`.
2. **LinkBMS → ⋮ → Zmień konfigurację** → właściwy adres.
3. Zarezerwuj ten adres w routerze.

Po wymianie BMS na nowy (inne ID) dodaj go jako nowe urządzenie.

## Wszystkie encje „niedostępne”

BMS nie odpowiada dłużej niż 30 s (pojedyncze nieudane odczyty są pomijane). Integracja ponawia odczyt w każdym cyklu i sama wraca, gdy BMS znów odpowie.
Jeśli BMS był niedostępny już przy starcie HA, integracja ponawia uruchomienie w tle.

Częste krótkie przerwy: zwiększ **interwał odczytu** (np. z 2 s do 5–10 s) — przy bardzo częstym odpytywaniu BMS bywa przeciążony.

## Encja „niedostępna” tylko na dashboardzie, nie ma jej na liście

Encja jest wyłączona — od 1.1.0 część encji diagnostycznych jest domyślnie wyłączona w nowych instalacjach. Włączenie: [Encje](07-encje.md#encje-domyślnie-wyłączone).

## Brakuje encji modułu albo ogniwa

Encje modułów powstają przy starcie integracji. Jeśli moduł nie odpowiadał w tym momencie, przeładuj integrację: **⋮ → Załaduj ponownie**. Szczegóły: [Encje](07-encje.md#które-ogniwa-i-moduły-dostają-encje).

## Zmiana parametru „wraca” do starej wartości

- Zapis odbywa się 4 s po ostatniej zmianie — w tym czasie wartość nie jest jeszcze w BMS.
- Jeśli wartość wróciła po ok. 30 s, BMS odpowiadał, ale nadal podawał inną wartość. Powiadomienie **„LinkBMS — błąd zapisu”** pokazuje obie wartości, a w logu jest `not confirmed by BMS`.
- Jeśli pojawiło się powiadomienie **„LinkBMS — błąd zapisu”**, przyczyna jest w jego treści (brak połączenia, odrzucony zapis, reguła walidacji).
- Powiadomienie **„LinkBMS — zapis niepotwierdzony”** oznacza, że BMS nie odpowiada na odczyt parametrów. Nie wysyłaj zmiany ponownie — wynik pojawi się po pierwszym udanym odczycie.
- Powiadomienie **„LinkBMS — parametr zmieniony w panelu WWW”** oznacza, że zapis z HA wstrzymano, żeby nie nadpisać zmiany z panelu. Ustaw wartość w HA jeszcze raz, jeśli ma obowiązywać.

Opis mechanizmu: [Parametry BMS](06-parametry-bms.md#jak-działa-zapis).

## Komunikat walidacji przy zmianie parametru

Wartość łamie zależność między parametrami (np. napięcie wyłączenia ładowania niższe niż napięcie włączenia). Lista reguł: [Parametry BMS](06-parametry-bms.md#walidacja).

## Wartość w HA różni się nieco od panelu WWW BMS

- **Napięcie ogniwa o 1–2 mV, napięcie modułu o kilka setnych V, temperatura o 0,1 °C** — działanie filtra szumu: drobne zmiany nie zmieniają stanu encji. Wyłączenie: próg = 0 w **Konfiguruj** ([Konfiguracja](04-konfiguracja.md#filtr-szumu-pomiaru)).
- **Moc i prąd** — HA pokazuje średnią z ostatnich 30 s, panel WWW bieżący odczyt. Wyłączenie: **Okno uśredniania mocy i prądu = 0**.

## Baza danych rośnie szybko

Patrz [5. Historia i baza danych](05-historia-i-baza-danych.md): zalecane ustawienia, krótsza historia ogniw, jednorazowe usunięcie starej historii.

## Historia ogniw kończy się po dniu

To działanie opcji **Historia napięć ogniw (dni)** (domyślnie 1 dzień). Dłuższy okres: zwiększ wartość albo ustaw 0. Dane z długiego okresu są w statystykach — karta „Wykres statystyk”.

## Zmiana w panelu web BMS nie jest widoczna w HA

Konfiguracja BMS jest odczytywana co 60 s — poczekaj minutę. Natychmiastowe odświeżenie: przeładuj integrację.

## Logi debug

Dodaj do `configuration.yaml` i uruchom ponownie HA:

```yaml
logger:
  default: warning
  logs:
    custom_components.linkbms: debug
```

Albo bez restartu: **Ustawienia → Urządzenia i usługi → LinkBMS → ⋮ → Włącz rejestrowanie debugowania**, odtwórz problem, a potem wyłącz — HA pobierze plik logu.

## Zgłaszanie błędu

[Nowe zgłoszenie](https://github.com/edwardusnigmus/ha-linkbms/issues/new/choose) — dołącz:

1. wersję integracji i Home Assistant,
2. opis: co się dzieje i jak to odtworzyć,
3. **plik diagnostyki** (**⋮ → Pobierz diagnostykę**) — zawiera odpowiedzi BMS, bez adresu i ID urządzenia (od 1.1.6),
4. fragment logu z `linkbms`.

## Sieć

Integracja komunikuje się z BMS wyłącznie lokalnie, po HTTP:

| Zapytanie | Kiedy |
|---|---|
| `GET /data.json` | co interwał odczytu (1–30 s) |
| `GET /config.json` | co 60 s; po zapisie co 3 s aż do potwierdzenia (do 30 s) |
| `POST /config` | zapis parametrów, Reset BMS |

Internet nie jest potrzebny. BMS niezależnie łączy się z chmurą producenta (MQTT/TLS, port 8883) — blokada tego ruchu na routerze nie wpływa na integrację.
