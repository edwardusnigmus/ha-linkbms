# 12. Słownik

| Pojęcie | Znaczenie |
|---|---|
| **BMS** | *Battery Management System* — układ nadzorujący baterię: mierzy napięcia i temperatury, balansuje ogniwa, odcina ładowanie lub rozładowanie, gdy coś przekracza granice. |
| **Master** | główny sterownik LinkBMS: zbiera dane z modułów, steruje stycznikami, komunikuje się z inwerterem i siecią. |
| **Moduł (slave)** | płytka pomiarowa jednego modułu baterii; w HA osobne urządzenie `LinkBMS batX-Y`. |
| **String** | gałąź modułów połączonych szeregowo. `bat2-3` = string 2, moduł 3. |
| **Ogniwo** | pojedyncze ogniwo baterii (np. LiFePO4 3,2 V nominalnie); w module zwykle kilkanaście ogniw. |
| **SOC** | *State of Charge* — stan naładowania w %. |
| **Delta ogniw** | różnica między najwyższym a najniższym napięciem ogniwa — miara zrównoważenia pakietu. Mała delta = ogniwa równo naładowane. |
| **Balansowanie** | wyrównywanie napięć ogniw: BMS rozładowuje (przez rezystor) ogniwa o wyższym napięciu. |
| **Histereza** | dwa progi zamiast jednego: np. ładowanie wyłączane przy 3,45 V i ponownie dozwolone dopiero poniżej 3,40 V — żeby BMS nie przełączał się w kółko. |
| **Stycznik** | przekaźnik dużej mocy, który łączy lub odcina baterię od instalacji. |
| **OCP** | *Overcurrent Protection* — zabezpieczenie nadprądowe. |
| **OVP / UVP** | *Over/Under Voltage Protection* — zabezpieczenie przed za wysokim / za niskim napięciem ogniwa. |
| **CAN** | magistrala komunikacji BMS ↔ inwerter; BMS przekazuje nią m.in. dopuszczalne prądy i napięcia ładowania. |
| **PDU** | *Power Distribution Unit* — część rozdzielcza pakietu; BMS mierzy napięcie na jej wejściu i wyjściu. |
| **RSSI** | siła sygnału WiFi w dBm (bliżej 0 = lepiej, np. −55 dobry, −80 słaby). |
| **Encja** | pojedyncza wartość w Home Assistant (np. napięcie ogniwa 5 w module bat1-1). |
| **Urządzenie** | grupa encji w HA odpowiadająca fizycznemu urządzeniu (pakiet, moduł). |
| **Recorder** | część HA zapisująca historię stanów do bazy danych. |
| **Statystyki długoterminowe** | godzinowe minimum, średnia i maksimum encji pomiarowych, trzymane przez HA bezterminowo. |
| **Filtr szumu (próg zmiany)** | encja zmienia stan dopiero, gdy wartość zmieni się o więcej niż próg — drobne wahania pomiaru nie trafiają do bazy. |
| **Uśrednianie** | zamiast każdego odczytu do HA trafia średnia z okna czasowego (moc, prąd). |
| **HACS** | *Home Assistant Community Store* — instalator i aktualizator dodatków społeczności. |
