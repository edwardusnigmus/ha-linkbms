# Bezpieczeństwo

## Zgłaszanie podatności

Jeśli znajdziesz problem z bezpieczeństwem (np. sposób, w jaki integracja mogłaby zapisać do BMS niebezpieczne wartości z pominięciem walidacji, albo ujawnić dane), **nie zgłaszaj go w publicznym Issue**.

Użyj prywatnego zgłoszenia na GitHubie: zakładka **Security → Report a vulnerability** w tym repozytorium. Opisz:

- wersję integracji i Home Assistant,
- na czym polega problem i jak go odtworzyć,
- możliwy skutek.

Zgłoszenie zostanie potwierdzone, a poprawka wydana w kolejnej wersji z opisem w CHANGELOG.

## Obsługiwane wersje

Poprawki bezpieczeństwa trafiają do najnowszej wersji. Aktualizuj integrację przez HACS.

## O integracji

- Integracja komunikuje się z BMS wyłącznie w sieci lokalnej, po HTTP (`GET /data.json`, `GET /config.json`, `POST /config`). BMS nie ma uwierzytelniania — każdy w tej sieci może odczytać i zmienić jego ustawienia, z HA lub bez. Rozważ umieszczenie BMS w osobnej sieci (VLAN) dostępnej tylko dla Home Assistant.
- Integracja nie wysyła danych do internetu.
- Plik diagnostyki nie zawiera adresu ani ID BMS (od 1.1.6). Pliki ze starszych wersji zawierają je jawnie.
