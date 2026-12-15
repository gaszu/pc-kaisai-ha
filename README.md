# PC Kaisai dla Home Assistant

Panel do wyboru źródła ogrzewania w instalacji z pompą ciepła Kaisai i kotłem Bosch ze sterownikiem CT200. Integracja używa encji dostępnych w Home Assistant. Własny panel pokazuje stan obu źródeł, postęp przełączania i pomiary aktualnie wybranego urządzenia. Kliknięcie pomiaru otwiera okno encji Home Assistant.

Wymagany Home Assistant Core **2025.12.0 lub nowszy**. Integracja jest dostępna dla administratorów.

## Instalacja

<!-- ha-marketplace:exclude-start -->
W Marketplace wyszukaj **PC Kaisai**. Jeśli integracja nie jest jeszcze dostępna w katalogu, możesz dodać jej repozytorium z linku.

[Otwórz PC Kaisai w Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=gaszu&repository=pc-kaisai-ha&category=integration)

- **Home Assistant 2026.11 i nowszy** – wybierz **Ustawienia → Marketplace → Dodaj z linku** i wpisz `gaszu/pc-kaisai-ha`. Jeśli Marketplace poprosi o typ, wybierz **Integracja**. Dodanie repozytorium wymaga połączenia Marketplace z GitHubem.
- **Home Assistant 2025.12–2026.10** – wybierz w HACS **Repozytoria niestandardowe**. Dodaj `gaszu/pc-kaisai-ha` jako **Integrację**.
<!-- ha-marketplace:exclude-end -->

1. Otwórz kartę **PC Kaisai** i zainstaluj integrację. Uruchom ponownie Home Assistant, jeśli sklep o to poprosi.
2. Przejdź do **Ustawienia → Urządzenia oraz usługi → Dodaj integrację** i wybierz **PC Kaisai**.
3. Wybierz encje i wpisz dokładne nazwy programów CT200. Panel **PC Kaisai** pojawi się w menu bocznym administratora.

Alternatywnie pobierz [paczkę wydania](https://github.com/gaszu/pc-kaisai-ha/releases/latest), rozpakuj ją bezpośrednio w katalogu konfiguracji Home Assistant i uruchom ponownie Home Assistant. Po rozpakowaniu plik manifestu powinien znajdować się pod ścieżką `custom_components/pc_kaisai/manifest.json`. Krok dodania integracji jest taki sam. Ustawienia zapisują się w Home Assistant.

## Pierwsza konfiguracja

Przycisk **Ustawienia** w panelu PC Kaisai otwiera formularz z zapisanymi encjami, programami CT200, parametrami przełączania i ścieżką widoku. Wybierz **Zapisz**, aby zastosować zmiany.

Jeśli masz już własny widok PC Kaisai w Home Assistant, integracja otworzy go z menu bocznego **PC Kaisai**. Pole **Ścieżka widoku instalacji** domyślnie wskazuje `lovelace/pc-kaisai`. Wpisz inną lokalną ścieżkę w formacie `panel/widok`, jeśli widok znajduje się gdzie indziej. Puste pole włącza podstawowy panel integracji.

Widok instalacji zachowuje lokalny motyw oraz karty, schemat, wykresy, pomiary i nastawy z wybranego widoku. Karta sterowania integracji znajduje się na górze. Gdy układ odpowiada wcześniejszemu widokowi PC Kaisai, karta przejmuje miejsce poprzedniego komunikatu i przycisków wyboru źródła, a powiązane pomiary pozostają na swoich miejscach. Edycje wykonuj w oryginalnym widoku Home Assistant. Projekt używa kart niestandardowych już zainstalowanych na tej samej instancji.

| Rola | Wymagana encja |
| --- | --- |
| Zezwolenie na pracę pompy ciepła | Osobny przełącznik `switch` |
| Zezwolenie na pracę kotła | Osobny przełącznik `switch` |
| Program ogrzewania Bosch | Encja `climate` z obsługą programów |
| Pobór pompy ciepła | Czujnik mocy chwilowej w W albo kW |
| Modulacja palnika | Czujnik w % |
| Modulacja pompy obiegowej Bosch | Osobny czujnik w % |

Dla obu przełączników stan `on` musi oznaczać zezwolenie na pracę. Wejścia muszą odpowiadać rzeczywistym stanom instalacji. Domyślne nazwy programów to `Program10p` dla pompy ciepła i `Pokój tv` dla kotła. Wpisz nazwy dokładnie tak, jak pokazuje je Twoja encja termostatu. Dodatkowo można przypisać temperatury, energię pobraną, częstotliwość sprężarki, tryb pracy pompy i moc kotła.

Przy migracji można wcześniej zapisać lokalny profil `pc_kaisai_setup.json` w katalogu konfiguracji Home Assistant. Przy pierwszym otwarciu kreatora plik podstawi dostępne encje i nazwy programów CT200. Sprawdź wartości w formularzu przed zapisem. Kreator działa również bez pliku, a zapisana konfiguracja jest edytowalna w ustawieniach integracji.

Przykład lokalnego profilu z fikcyjnymi encjami

```json
{
  "heat_pump_relay": "switch.zezwolenie_pompy",
  "boiler_relay": "switch.zezwolenie_kotla",
  "thermostat": "climate.sterownik_bosch",
  "heat_pump_power": "sensor.pobor_pompy",
  "boiler_modulation": "sensor.modulacja_palnika",
  "boiler_pump_modulation": "sensor.modulacja_pompy_kotla",
  "heat_pump_preset": "Program10p",
  "boiler_preset": "Pokój tv"
}
```

## Co się dzieje po wybraniu źródła

- **Pompa ciepła** – integracja wyłącza zezwolenie kotła i ustawia program CT200 dla pompy. Czeka na osobne odczyty **0% modulacji palnika** i **0% modulacji pompy obiegowej Bosch**, otrzymane po wykonaniu poleceń.
- **Kocioł** – integracja wyłącza zezwolenie pompy, ustawia program CT200 dla kotła i czeka na świeży pomiar poboru pompy **poniżej 25 W**. Próg można zmienić w konfiguracji.
- W obu kierunkach integracja odczytuje stan poprzedniego przekaźnika i programu przed włączeniem wybranego źródła. Domyślnie pomiar może mieć maksymalnie **180 s**, a oczekiwanie na zatrzymanie trwa do **900 s**. Upływ tego czasu zatrzymuje przełączenie. Oba źródła mogą wtedy pozostać wyłączone. Panel pokazuje powód i pozwala ponowić wybór po przywróceniu poprawnych odczytów.

Panel rozpoznaje wybrane źródło ze stanów przekaźników. Aktywny przekaźnik oznacza zezwolenie na pracę. Pracę palnika, pompy i sprężarki widać w ich własnych pomiarach. Dodanie integracji, ponowne wczytanie i restart Home Assistant pozostawiają sterowanie w stanie odczytanym z encji.

## Automatyzacje i migracja

Automatyzacje mogą wybrać źródło przez akcję Home Assistant. Akcja przyjmuje polecenie, a stan i wynik przełączenia pokazuje panel.

```yaml
action: pc_kaisai.select_source
data:
  source: heat_pump  # albo gas_boiler
```

Przy migracji zachowaj kopię wcześniejszego panelu i automatyzacji. Przed pierwszym przełączeniem przez nową integrację wyłącz starsze automatyzacje, które sterują tymi samymi przekaźnikami lub zmieniają program przy wyborze źródła. Na potrzeby wycofania zmiany wyłącz integrację z poziomu ustawień i przywróć poprzednie sterowanie. Blokady, zabezpieczenia i instalację hydrauliczną obsługują sterowniki urządzeń oraz osprzęt instalacji.

[Wydania](https://github.com/gaszu/pc-kaisai-ha/releases) · [Zgłoszenia](https://github.com/gaszu/pc-kaisai-ha/issues)
