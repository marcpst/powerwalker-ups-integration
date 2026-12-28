# PowerWalker UPS Integration

A self-contained, **read-only** Home Assistant integration for the **PowerWalker VFI 1500 ICT IoT** UPS over Modbus TCP. It owns its connection, coordinator and entities; it does **not** use Home Assistant's native `modbus` or `ups` integrations and requires no YAML sensors, templates or automations.

[Polski README](README.pl.md) · [Companion card](https://github.com/marcpst/powerwalker-ups-card) · [Changelog](CHANGELOG.md) · [Release notes 2.0.0](docs/RELEASE_NOTES_2.0.0.md)

## Supported hardware — exactly one confirmed model

| Item | Confirmed value |
|---|---|
| Commercial model / device name | **PowerWalker VFI 1500 ICT IoT** |
| Modbus manufacturer identifier | `PHOENIXTEC` |
| Modbus protocol model identifier | `RT 1.5K` — diagnostic value, never used as the marketing name |
| Interface | Modbus TCP, default port `502`, Unit ID `1` |
| Integration domain | `powerwalker_ups` (never `ups`) |

No other PowerWalker model is claimed or enabled. The decoder is layered by model/register-map definitions so future confirmed maps can be added without copying the integration. Unknown manufacturer or model identifiers are rejected during setup with `unsupported_device`.

## Requirements

- Home Assistant **2026.10.0 or newer**; this release was tested with **Home Assistant 2026.10.4 on Python 3.14.11** in the real Home Assistant test harness. Newer versions are not automatically claimed compatible.
- `pymodbus==3.13.1`, declared in the integration manifest and installed automatically by Home Assistant.
- Network route from HAOS to the UPS Modbus TCP port (LAN/VLAN; no cloud or vendor account).
- A DHCP reservation (or static address) for the UPS is recommended. The integration itself stores no credentials.

This is independent of the optional [PowerWalker UPS Card](../powerwalker-ups-card), Halcyon, WANAS or any other custom card/theme.

## Installation with HACS

These files are laid out as a standalone HACS **Integration** repository; the intended public repository is `marcpst/powerwalker-ups-integration` (release `v2.0.0`). Until that repository and its release exist, use the local installation fallback.

1. HACS → **⋮ → Custom repositories** → add `https://github.com/marcpst/powerwalker-ups-integration` with category **Integration**.
2. Install **PowerWalker UPS** release `2.0.0`.
3. Restart Home Assistant if HACS requests it (new Python code cannot hot-load).
4. Go to **Settings → Devices & services → Add integration → PowerWalker UPS**.

Manual fallback: copy `custom_components/powerwalker_ups/` into `/config/custom_components/powerwalker_ups/` and restart Home Assistant. Do not copy `tests/`, `scripts/` or repository metadata into `custom_components`.

Installing the integration does **not** install a Lovelace card. Install the [companion card separately](https://github.com/marcpst/powerwalker-ups-card).

## UI configuration

No YAML is required. The user flow asks only for:

| Field | Default | Validation |
|---|---:|---|
| Host / IP address | required | IPv4/IPv6 literal or valid hostname; no scheme, spaces or URL path |
| Port | `502` | integer `1–65535` |
| Unit ID | `1` | integer `1–247` |

Before creating an entry, setup probes the device with read-only FC3 requests: identifiers `0x0000–0x003F`, configuration `0x00E0–0x00EF`, warnings `0x0060–0x0062`, status `0x0070–0x0074`, measurements `0x0080–0x00B0`. The temporary probe client is always closed. A config entry is created only after a supported identity and all required blocks validate.

The unique ID is the normalized endpoint `host:port:unit_id`; the same endpoint cannot be added twice. The entry title and device model use the commercial name, for example `PowerWalker VFI 1500 ICT IoT (192.0.2.10)`.

Errors shown in the form:

| Error key | Meaning |
|---|---|
| `cannot_connect` | TCP/Modbus transport connection failed |
| `timeout` | Connect or request timed out |
| `invalid_unit_id` | Identifiers rejected / no supported UPS at that Unit ID |
| `invalid_response` | Invalid or unexpected Modbus response |
| `unsupported_device` | Identifier is not the confirmed `PHOENIXTEC` / `RT 1.5K` device |
| `missing_registers` | A required later register block is missing, short or rejected |
| `invalid_host` | Host field syntax is invalid |
| `already_configured` | Normalized endpoint already exists |
| `unknown` | Unexpected validation failure (logged with traceback) |

**Options flow** exposes only **Polling interval** in seconds: default `15`, range `5–3600`. Changing it saves options and reloads the config entry; the old coordinator/client shuts down and a new one starts. Host, port and Unit ID are not exposed as options because invalid values could silently read the wrong register map.

## Connection and polling architecture

- One `PowerWalkerCoordinator` (`DataUpdateCoordinator[PowerWalkerSnapshot]`) per config entry.
- One `PowerWalkerPoller` with one lazily created asynchronous `pymodbus` client, protected by one `asyncio.Lock`; the same client is reused across polls.
- No blocking Modbus calls on the event loop; only `async` pymodbus calls.
- Failed requests close the client; the next scheduled poll reconnects (retry count `0`, reconnect delay `0` are deliberate so the coordinator owns retry/scheduling).
- Connection timeout is 3 seconds. There are no write calls, coils, control services or UPS shutdown functions.

| Block | Start | Registers | Read frequency |
|---|---:|---:|---|
| Identifiers (ASCII manufacturer/model/firmware/serial) | `0x0000` | 64 | once, cached in the poller |
| Configuration | `0x00E0` | 16 | once, cached in the poller |
| Warnings | `0x0060` | 3 | every poll |
| Status | `0x0070` | 5 | every poll |
| Measurements | `0x0080` | 49 | every poll |

After the first refresh, each poll uses **three FC3 block requests** for all entities — there is no request per entity. Static identity/configuration survive a transport outage (`static_data_cached`), while entity availability follows the coordinator. Unload/reload/HA shutdown calls `async_shutdown()` and closes the client.

`0xFFFF` readings are unavailable (`None`/`unavailable`/`—`), never displayed as valid measurements. Multi-byte ASCII decoding stops at NUL and ignores invalid trailing data. Battery runtime requires both minute and second registers; documented raw battery-voltage semantics remain diagnostic-only until confirmed.

## Devices and entities

One Device Registry device per config entry: identifiers `{(powerwalker_ups, entry_id)}`, manufacturer `PHOENIXTEC`, commercial model, firmware as `sw_version`, serial number. All entities belong to it and have stable `unique_id = <entry_id>_<key>` plus explicit language-independent entity IDs.

**33 sensors (single-phase template):** `manufacturer`, `model` (raw Modbus diagnostic), `firmware`, `serial_number`, `mode`, `topology`, `battery_level`, `battery_status`, `battery_test_result`, `battery_runtime`, `battery_voltage_positive`, `battery_voltage_negative`, `temperature`, `input_frequency`, `bypass_frequency`, `bypass_voltage`, `input_phases`, `output_phases`, `input_source`, `bypass_phases`, `battery_cells`, `abm_status`, `rated_apparent_power`, `rated_active_power`, `nominal_output_voltage`, `nominal_output_frequency`, `load_segment_count`, plus phase R: `input_voltage_r`, `output_voltage_r`, `output_current_r`, `output_real_power_r`, `output_apparent_power_r`, `output_load_r`. IDs are `sensor.powerwalker_ups_<key>`.

**23 binary diagnostic sensors:** `binary_sensor.powerwalker_ups_load_segment_supported` and the 22 documented warning bits `binary_sensor.powerwalker_ups_warning_*` (`power_failure`, `low_battery`, `ups_failed`, `on_battery`, `battery_test_in_progress`, `bypass_active`, `communication_lost`, `going_shutdown`, `overtemperature`, `overload`, `epo_active`, `main_neutral_loss`, `main_phase_error`, `site_fault`, `bypass_abnormal`, `bypass_phase_error`, `battery_open`, `battery_overcharge`, `overload_warning`, `fan_lock`, `maintain_cover_open`, `charger_fault`). `problem` bits use the binary sensor `problem` device class; informational bits such as `on_battery` keep correct boolean semantics.

On a device reporting multiple input/output phases, phase S/T measurement entities are added automatically and missing optional registers remain unavailable. A single-phase confirmed device creates 56 entities total. Multiple config entries create independent devices, unique IDs, coordinators and clients; Home Assistant suffixes colliding second-device entity IDs as usual.

## Diagnostics

**Settings → Devices & services → PowerWalker UPS → Diagnostics** downloads JSON: domain/version, entry ID/title, normalized connection settings, last update success, last error/type, consecutive failures, last successful timestamp, static-cache flag, last read block names, decoded snapshot and raw register blocks with hex values. There are no credentials or secrets. Diagnostics are read-only and useful for register-level troubleshooting.

## Troubleshooting

| Symptom | Check |
|---|---|
| `cannot_connect` / `timeout` | From a LAN host run `nc -vz 192.0.2.10 502`; verify VLAN/firewall, port, UPS network module and no other master exhausting connections |
| `invalid_unit_id` | Confirm slave/Unit ID (default `1`). Some gateways express a wrong unit as a timeout instead of an exception, so both errors can originate at this boundary |
| `unsupported_device` | Diagnostics/identifiers must report manufacturer `PHOENIXTEC`, model `RT 1.5K`. Do not force another model |
| `missing_registers` | A later required block returned an exception or short reply; check firmware/model and gateway register mapping |
| Entities become `unavailable` | Inspect coordinator last error, UPS reachability and polling interval; integration reconnects on the next poll |
| Sensors absent | Verify config entry is loaded and integration domain `powerwalker_ups`; native `sensor.ups_*` YAML entities are unrelated and never adopted |

Do not test with Modbus write tools. Only FC3 reads are in scope.

## Update and uninstall

- **Update:** HACS installs the new release and rewrites `custom_components/powerwalker_ups`; restart HA once after updating Python code. Entity unique IDs and the config entry schema (`version 1, minor 1`) remain compatible with 1.x in-place replacement.
- **Uninstall:** remove the integration/device in HA, then uninstall via HACS (or remove the custom component directory) and restart. Historical Recorder data is not deleted by this integration. Before removing anything used by dashboards/automations, migrate those consumers first.

## Security and limitations

- Only Modbus function **03 (Read Holding Registers)** is implemented; no FC05/06/15/16, coils, services, telemetry, cloud calls or external dependencies beyond `pymodbus`.
- Intended for trusted LANs. Modbus TCP is not encrypted or authenticated.
- Confirmed hardware only: **PowerWalker VFI 1500 ICT IoT**. No other model or three-phase hardware is claimed verified, even though decoder/entity layout is phase-aware.
- This repository was prepared and tested offline/in an isolated HA harness; it has not been published to HACS/GitHub or migrated into production by this work. HACS cloud recognition, GitHub releases and physical-device retesting remain release-owner steps documented in the project report.
- MIT license — see [LICENSE](LICENSE).
