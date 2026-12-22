# TODO — LinkBMS HA

## Zaplanowane
- [ ] **Automatyczne wykrywanie nowych modułów i ogniw** — dziś encje modułów powstają przy starcie integracji (restart HA / przeładowanie). Slave, który nie odpowiadał w chwili startu, nie dostaje encji do następnego restartu. Dodawać encje w trakcie działania, gdy w `/data.json` pojawi się nowy `batX-Y` lub ogniwo > 0,5 V. Do ustalenia: jak BMS raportuje niedziałający slave (brak klucza czy zera).

## Pomysły
- [ ] Alarmy BMS jako binary sensory (`dV`, `TMx`, `TMn`, `VCN`, `can`, `B1`/`B2`, `Sts`) + przykładowa automatyzacja z powiadomieniem — potrzebny plik diagnostyki pobrany podczas zdarzenia
- [ ] Energia kWh „do baterii” / „z baterii” do panelu Energia (liczona z mocy, zachowywana po restarcie)
- [ ] Usługa `linkbms.set_config` — kilka parametrów jednym zapisem (profile w automatyzacjach)
- [ ] Progi ochronne z `/config.json` jako sensory: OVP/UVP, OVA/UVA, OTP/UTP, dVA/dVP
- [ ] Zgłoszenie w „Naprawach” HA, gdy BMS nie odpowiada > 10 min

## Repo i dashboard
- [ ] README i dokumentacja w języku angielskim (pomocniczo, PL zostaje główny)
- [ ] Zrzuty ekranu do README i podręcznika (lista: `docs/images/README.md`)
- [ ] „Błąd konfiguracji” na kartach dashboardu — potrzebny tekst błędu z karty (najczęstsze przyczyny opisane w docs/08-dashboard.md)
- [ ] Karta-tabela jak w panelu web BMS, budowana automatycznie z liczby modułów
- [ ] (opcjonalnie) Polskie nazwy encji przez tłumaczenia — `entity_id` bez zmian

## Zrobione w 1.1.0
- [x] Uśrednianie mocy i prądu, filtry dla pozostałych encji, tolerancja pojedynczych błędów odczytu
- [x] Krótsza historia ogniw i modułów (opcje w dniach), statystyki zostają
- [x] Encje rzadko potrzebne domyślnie wyłączone w nowych instalacjach
- [x] Podręcznik po polsku, pliki repozytorium GitHub
