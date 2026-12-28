# Changelog — PowerWalker UPS integration (`powerwalker_ups`)

Wszystkie istotne zmiany w projekcie są dokumentowane w tym pliku. Format oparty na Keep a Changelog; wersjonowanie semver.

## [2.1.0] — 2026-12-28 (candidate, not published)

Maintenance and distribution-readiness release. **Local changes only; 2.0.0 remains the production version and existing tags are unchanged.**

### Fixed

- CI validation on current GitHub runners: removed the obsolete HACS action that rejected repositories without marketplace discovery topics; checks now target native Home Assistant Marketplace distribution.
- Official `hassfest` manifest validation: keys follow the required `domain`, `name`, then alphabetical order; `pymodbus` is declared as `>=3.13.1` instead of pinning Home Assistant's shared package.
- Anonymized snapshot used by decoder and real-HA tests now has matching anonymous encoded serial registers (`DEMOUPS00000001`), eliminating dependence on the removed real serial value. The test harness and production runtime code are otherwise unchanged.

### Changed

- Version metadata advanced to 2.1.0 in the manifest, runtime `VERSION`, package and release metadata. Config-entry schema, unique IDs and entity identifiers are unchanged.
- README (EN/PL), release notes and CI descriptions now describe native Marketplace or manual installation without requiring HACS. Historical 2.0.0 records remain intact for traceability.

## [2.0.0] — 2026-12-28

First product/HACS publication candidate. **Prepared and tested in an isolated harness; not published or deployed to production by this release preparation.**

### Added

- Standalone HACS integration payload: root `hacs.json`, `custom_components/powerwalker_ups/brand/icon.png` (256×256), English/Polish public README, MIT license, release metadata/notes and CI lint/unit/HA/HACS workflows.
- Typed validation errors in `errors.py`: timeout, wrong Unit ID, unsupported identity, missing registers, invalid protocol response and transport failure map to distinct config-flow messages.
- Real HA harness coverage: UI config/options flow, six typed errors + unknown, registry/device identities, all 56 single-phase and 68 three-phase-template entities, shared cache/client polling, options reload, unload/re-setup, first-refresh failure, unavailable recovery and diagnostics.

### Changed

- User flow accepts only host, port and Unit ID; probe validates supported identity plus every required FC3 block and always closes its temporary client.
- New entry title is commercial `PowerWalker VFI 1500 ICT IoT (<host>)`; raw `RT 1.5K` remains a clearly labelled diagnostic sensor only.
- Options expose only read-only polling interval (`15 s` default, `5–3600 s`, reload on save). Connection endpoint cannot be edited into an unsafe register-map mismatch.
- Host syntax validation and canonical endpoint identity avoid URL/whitespace/malformed-address mistakes.
- Release metadata/version aligned at 2.0.0; device/entity unique IDs and config-entry schema 1.1 stay compatible for in-place replacement.

### Security

- Runtime uses only asynchronous `pymodbus` FC3 reads with one client, one lock, one coordinator, bounded timeout, cached static blocks and reconnect/close lifecycle. No native `modbus` integration or YAML is required.


## [1.1.0] — 2026-12-27

### Dodano

- `OFFICIAL_MODEL` / `COMMERCIAL_MODEL_NAMES` i czysty helper `commercial_model_name()`: potwierdzony kod Modbus `RT 1.5K` jest mapowany na nazwę handlową `PowerWalker VFI 1500 ICT IoT` wyłącznie w metadanych urządzenia (`DeviceInfo.model`); nieznane kody pozostają bez zmian.
- Domyślna nazwa urządzenia w config/options flow oraz w `DeviceInfo.name`: `PowerWalker VFI 1500 ICT IoT` (nadal konfigurowalna polem `name`).

### Zmieniono

- Encja diagnostyczna `sensor.powerwalker_ups_model` nadal zwraca surową odpowiedź rejestru `RT 1.5K`; nie zmieniono identyfikatorów encji, `unique_id`, `entry_id` ani identyfikatora urządzenia.
- Opisy pola `name` w `strings.json` i tłumaczeniach PL/EN wskazują nową nazwę domyślną.
- `manifest.json`: wersja `1.1.0`.

### Bezpieczeństwo

- Brak zmian w warstwie Modbus: nadal wyłącznie FC3 `read_holding_registers`, bez zapisu i bez zmian pollera, rejestrów ani interwału 15 s.

## [1.0.0] — 2026-12-27

### Dodano

- Dedykowana domena `powerwalker_ups`, własny Device Registry i Entity Registry (`unique_id = {entry_id}_{key}`, `has_entity_name=True`) oraz jawne kanoniczne identyfikatory encji `sensor.powerwalker_ups_*` / `binary_sensor.powerwalker_ups_*`, niezależne od języka UI (PL native entity IDs w HA 2026.12).
- Config flow (host, port, unit_id, scan_interval, name) z walidacją połączenia przez read-only probe identyfikatorów i statusu; options flow z automatycznym przeładowaniem wpisu (`OptionsFlowWithReload`).
- Jeden `DataUpdateCoordinator` na config entry, jeden współdzielony klient pymodbus TCP i jeden `asyncio.Lock`; jeden poller z odczytami wyłącznie FC3.
- Grupowanie odczytów: 3 bloki cykliczne (`0x0060–0x0062`, `0x0070–0x0074`, `0x0080–0x00B0`) i 2 bloki statyczne cache'owane raz przy setupie (`0x0000–0x003F`, `0x00E0–0x00EF`).
- Centralny model adresów 0-based w `registers.py` (bez przesunięcia ±1); dekodery ASCII (NUL), statusów, 22 bitów ostrzeżeń, pomiarów i konfiguracji; obsługa `0xFFFF` jako `None`/unavailable; łączenie runtime minut+sekund.
- Encje: 45 sensorów (27 statycznych i 18 fazowych, w tym fazy R/S/T tworzone warunkowo) i 23 binary sensory (22 ostrzeżenia + obsługa segmentów obciążenia), poprawne klasy/jednostki/precyzja.
- Diagnostyka z surowymi blokami hex+decimal, stanem błędów i surową wartością `0x00E2` (K-02 bez interpretacji napięcia).
- Pełne tłumaczenia PL i EN (`strings.json`, `translations/pl.json`, `translations/en.json`).
- Testy standardowe: dekodery, poller, reconnect, żądania FC3 na cykl, brak zapisu, helpery flow, spójność encji/tłumaczeń, fixture z rzeczywistego odczytu read-only; opcjonalny test harness HA (SKIP bez pakietów).

### Bezpieczeństwo

- Wyłącznie odczyt: brak metod zapisu, brak FC06/FC16, brak encji/usług sterujących.
- Nie zmieniono istniejącej konfiguracji HA, encji `sensor.ups_*`, dashboardów, automatyzacji ani host-checks.

### Ograniczenia

- Wdrożono i zweryfikowano na produkcyjnym HAOS 2026.12.3 (2026-12-27); weryfikacja: config entry `loaded`, 56 encji, aktualizacje co 15 s, brak błędów integracji w logach.
- K-01: rozbieżność nazwy handlowej modelu (do decyzji); K-02: niepotwierdzona semantyka `0x00E2`.
- Kompatybilność sprawdzona wobec HA Core `2026.12.3` i `pymodbus==3.13.1`; inne wersje nieprzetestowane.
