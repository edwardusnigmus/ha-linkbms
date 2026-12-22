# 8. Dashboard

W repozytorium jest przykładowy dashboard: [`examples/lovelace_dashboard.yaml`](../examples/lovelace_dashboard.yaml).

| Zakładka | Zawartość |
|---|---|
| **Przegląd** | status, SOC, moc, prąd, napięcia, temperatury, energia, łączność, limity CAN |
| **Moduły** | każdy moduł: napięcie, delta, temperatury i siatka napięć ogniw z kolorami |
| **Konfiguracja** | 9 parametrów BMS i Reset |

## Wymagane karty

Z HACS (sekcja **Frontend**):

- [button-card](https://github.com/custom-cards/button-card)
- [Mushroom](https://github.com/piitaya/lovelace-mushroom)

Po instalacji kart odśwież przeglądarkę (Ctrl+F5 / wyczyść pamięć podręczną aplikacji mobilnej).

## Instalacja

Plik zawiera kompletny dashboard z trzema widokami (zakładkami). Dwie możliwości:

**Jako nowy dashboard**

1. **Ustawienia → Dashboardy → + Dodaj dashboard → Nowy dashboard od zera**, nazwa np. „Bateria”.
2. Otwórz dashboard → ✏️ (edycja) → ⋮ → **Edytor kodu**.
3. Wklej zawartość `lovelace_dashboard.yaml` → **Zapisz**.

**Jako zakładki w istniejącym dashboardzie**

1. Otwórz swój dashboard → ✏️ → ⋮ → **Edytor kodu**.
2. Z pliku skopiuj elementy listy `views:` (każdy zaczyna się od `- title:`) i wklej je na końcu listy `views:` swojego dashboardu.
3. **Zapisz** — zakładki „Przegląd”, „Moduły”, „Konfiguracja” pojawią się u góry.

Na koniec dopasuj encje do swojej instalacji (poniżej).

## Dopasowanie do swojej instalacji

### 1. Prefiks encji pakietu

Przykład używa encji pakietu z prefiksem `linkbms_`, np. `sensor.linkbms_state_of_charge`.
W Twojej instalacji encje pakietu zawierają ID BMS, np. `sensor.linkbms_a1b2c3_state_of_charge`
(sprawdź: **Ustawienia → Urządzenia i usługi → Encje**, wyszukaj `state_of_charge`).

Encje modułów (`linkbms_bat1_1_…`) są takie same w każdej instalacji — ich nie zmieniaj.

Najprościej zamienić prefiks w edytorze z wyrażeniami regularnymi (VS Code, add-on Studio Code Server lub File editor z obsługą regex):

| Szukaj (regex) | Zamień na |
|---|---|
| `linkbms_(?!bat)` | `linkbms_a1b2c3_` ← Twoje ID małymi literami |

Albo jednym poleceniem w terminalu (np. add-on Terminal & SSH), przed wklejeniem do HA:

```bash
sed -e 's/linkbms_bat/__KEEP__/g' -e 's/linkbms_/linkbms_a1b2c3_/g' -e 's/__KEEP__/linkbms_bat/g' \
  lovelace_dashboard.yaml > moj_dashboard.yaml
```

### 2. Liczba modułów i ogniw

Zakładka **Moduły** jest przygotowana dla 8 modułów (`bat1-1` … `bat2-4`) po 16 ogniw.

- Mniej modułów — usuń sekcje modułów, których nie masz.
- Więcej modułów lub ogniw — skopiuj sekcję modułu i zmień numer (`bat2_4` → `bat2_5`) albo dodaj kafelki ogniw.

### 3. Progi kolorów ogniw

Kafelki ogniw zmieniają kolor w zależności od napięcia (szablon `background-color` w każdej karcie `button-card`):

```yaml
- background-color: >
    [[[ if (entity.state < 3.20) return '#BFDBFE'; if (entity.state > 3.45) return '#FECACA'; return '#BBF7D0'; ]]]
```

- niebieski — poniżej 3,20 V, zielony — 3,20–3,45 V, czerwony — powyżej 3,45 V.

To szeroki zakres dla ogniw LiFePO4. Dopasuj progi do swojej chemii i pakietu — zamiana `3.20` i `3.45` w całym pliku zmienia wszystkie kafelki naraz.

### 4. Encje domyślnie wyłączone

W nowych instalacjach (od 1.1.0) część encji diagnostycznych jest domyślnie wyłączona, m.in. WiFi RSSI, PDU in/out, limity CAN, temperatury płytek slave. Karty z tymi encjami pokażą „Encja niedostępna” — włącz encję ([Encje](07-encje.md#encje-domyślnie-wyłączone)) albo usuń kartę.

## „Błąd konfiguracji” / „Custom element doesn't exist”

- Brakuje karty z HACS (button-card lub Mushroom) albo przeglądarka ma starą wersję w pamięci podręcznej — zainstaluj kartę i odśwież stronę.
- Karta wskazuje encję, której nie ma w Twojej instalacji (inny prefiks albo moduł, którego nie masz) — patrz punkty 1, 2 i 4.
