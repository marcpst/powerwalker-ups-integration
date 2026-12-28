# PowerWalker UPS Integration

A self-contained, **read-only** Home Assistant integration for the **PowerWalker VFI 1500 ICT IoT** UPS over Modbus TCP. It creates its own device, entities and coordinator under the `powerwalker_ups` domain. It does not depend on Home Assistant's built-in `modbus` or `ups` integrations, YAML packages, templates or custom themes.

[Read this in Polish](README.pl.md) · [Companion card](https://github.com/marcpst/powerwalker-ups-card) · [Changelog](CHANGELOG.md) · [2.1.0 release notes](docs/RELEASE_NOTES_2.1.0.md)

## Features

- One dedicated `DataUpdateCoordinator` and one shared asynchronous Modbus TCP client per UPS.
- Batched FC3 reads: three small requests per poll cover every live measurement, warning and status. No request is made for each entity.
- Automatic reconnect after a communication failure or Home Assistant restart.
- UI setup with a connection test; polling interval adjustable without editing YAML.
- Own Device Registry entry and stable, language-independent entity IDs.
- Explicit `unavailable` state for registers returning `0xFFFF` and when the UPS is unreachable.
- Downloadable diagnostics with the decoded snapshot and raw register blocks.
- Strictly read-only: the integration contains no Modbus write operation and exposes no services that change the UPS.

## Supported hardware

| Item | Confirmed value |
|---|---|
| Commercial model | **PowerWalker VFI 1500 ICT IoT** |
| Modbus manufacturer identifier | `PHOENIXTEC` |
| Modbus protocol model identifier | `RT 1.5K` (diagnostic value only) |
| Interface | Modbus TCP, default port `502`, Unit ID `1` |
| Integration domain | `powerwalker_ups` |

Only this model is verified. Setup rejects unknown manufacturer or model identifiers with `unsupported_device` rather than using an unverified register map. The decoder is layered so further models can be added once their maps are confirmed.

## Requirements

- Home Assistant **2026.10.0 or newer**. The integration and its automated Home Assistant harness are tested against Home Assistant 2026.10.4 and Python 3.14.11; do not assume untested future versions are compatible.
- Python dependency `pymodbus>=3.13.1`, declared in the manifest and resolved by Home Assistant. The test harness uses pymodbus 3.13.1. The minimum constraint lets the integration follow compatible Home Assistant updates.
- Network access from Home Assistant to the UPS Modbus TCP port on a trusted LAN/VLAN. No cloud account or vendor credentials are needed.
- A DHCP reservation or static address for the UPS network module is recommended.

The integration is independent of the optional PowerWalker UPS Card and works without any custom dashboard, theme or card. It does not require Halcyon or WANAS.

## Installation

### Home Assistant Marketplace

On Home Assistant versions with the native **Marketplace** (confirmed on production Home Assistant 2026.12.3):

1. Go to **Settings → Marketplace → Add from link**.
2. Enter `https://github.com/marcpst/powerwalker-ups-integration` and create the custom repository. Marketplace recognizes it as an **Integration** from `custom_components/powerwalker_ups/manifest.json`.
3. Open **PowerWalker UPS** in Marketplace and select **Install**.
4. Restart Home Assistant after installing or updating Python code, if prompted.
5. Go to **Settings → Devices & services → Add integration → PowerWalker UPS**.

The repository keeps its `hacs.json` because native Marketplace still reads that repository metadata file; this does **not** mean HACS is required. HACS is not supported on Home Assistant 2026.11 and newer.

### Manual installation

Copy only the `custom_components/powerwalker_ups/` directory to `/config/custom_components/powerwalker_ups/` on the Home Assistant host and restart Home Assistant. Do not copy `tests/`, `scripts/`, `docs/` or repository metadata into `custom_components`. No YAML or template sensor is needed.

The integration does not install the optional dashboard card. See the [PowerWalker UPS Card](https://github.com/marcpst/powerwalker-ups-card) for its separate installation.

## Configuration

Go to **Settings → Devices & services → Add integration** and search for **PowerWalker UPS**. The form has three connection fields:

| Field | Default | Validation |
|---|---:|---|
| Host / IP address | required | IPv4/IPv6 literal or valid hostname; no scheme, spaces or path |
| Port | `502` | integer `1–65535` |
| Unit ID | `1` | integer `1–247` |

Before creating an entry, the integration reads every required FC3 block and checks the device identity. The temporary test connection is always closed. A supported UPS immediately receives its device and entities; no YAML restart is necessary.

The entry title uses the commercial model and host, for example `PowerWalker VFI 1500 ICT IoT (192.0.2.10)`. The normalized connection endpoint is the unique ID, so the same `host:port:unit_id` cannot be added twice.

| Setup error | What it means |
|---|---|
| `cannot_connect` | TCP/Modbus connection could not be established |
| `timeout` | Connecting or reading took too long; a wrong Unit ID can also appear as a timeout |
| `invalid_unit_id` | The identifiers block was rejected or no supported UPS answered at that Unit ID |
| `invalid_response` | Unexpected or malformed Modbus response |
| `unsupported_device` | Manufacturer/model is not the confirmed `PHOENIXTEC` / `RT 1.5K` |
| `missing_registers` | A required block returned an exception or too few registers |
| `invalid_host` | Host syntax is invalid |
| `already_configured` | This endpoint already has an entry |
| `unknown` | Unexpected setup failure; details are logged |

**Options** contain only **Polling interval** (`scan_interval`): default `15` seconds, allowed range `5–3600` seconds. Saving reloads the entry and creates a new coordinator and client. Endpoint fields are deliberately not editable as options because changing them could silently apply the wrong register map.

## What the integration reads

| Block | Start address | Registers | Frequency |
|---|---:|---:|---|
| Identification (ASCII manufacturer, model, firmware, serial) | `0x0000` | 64 | once, cached |
| Configuration | `0x00E0` | 16 | once, cached |
| Warnings | `0x0060` | 3 | every poll |
| Status | `0x0070` | 5 | every poll |
| Measurements | `0x0080` | 49 | every poll |

Each poll after setup therefore performs only **three FC3 requests**. Static identification and configuration remain available from the cache during a temporary outage; entity availability still follows the coordinator. On unload, reload or Home Assistant shutdown the client is closed. A failed request closes the client and the next scheduled poll reconnects.

Only function code **03 (Read Holding Registers)** is used. There are no writes, coils, UPS control or shutdown calls. Timeouts are bounded at 3 seconds; only asynchronous Modbus calls are used. The native `modbus` integration is neither required nor modified.

## Device and entities

One Device Registry entry is created for each configured UPS. It reports manufacturer `PHOENIXTEC`, the commercial model, firmware as software version and the UPS serial number. Its entities have `unique_id = <entry_id>_<key>` and explicit IDs independent of the Home Assistant UI language.

### Sensors

All IDs follow `sensor.powerwalker_ups_<key>`. The 27 single-phase static sensors are:

- **Device and status:** `manufacturer`, `model` (raw Modbus value `RT 1.5K`, diagnostic), `firmware`, `serial_number`, `mode`, `topology`, `input_source`, `input_phases`, `output_phases`, `bypass_phases`, `battery_cells`, `abm_status`.
- **Battery and environment:** `battery_level`, `battery_status`, `battery_test_result`, `battery_runtime`, `battery_voltage_positive`, `battery_voltage_negative`, `temperature`.
- **Input and bypass:** `input_frequency`, `bypass_frequency`, `bypass_voltage`.
- **Configuration:** `rated_apparent_power`, `rated_active_power`, `nominal_output_voltage`, `nominal_output_frequency`, `load_segment_count`.

Six additional sensors are created for each reported phase (`_r`, `_s`, `_t`): `input_voltage`, `output_voltage`, `output_current`, `output_real_power`, `output_apparent_power` and `output_load`. For example, the first phase provides `sensor.powerwalker_ups_input_voltage_r` and `sensor.powerwalker_ups_output_load_r`.

Home Assistant shows translated names, units and device classes on each entity. Battery runtime requires both minute and second registers to be valid. A measurement returning `0xFFFF` is unavailable, never presented as zero. Raw battery-voltage channel semantics remain diagnostic-only until confirmed for this hardware.

### Binary sensors

IDs follow `binary_sensor.powerwalker_ups_<key>`:

- `load_segment_supported` — device capability, not a fault.
- Warning bits: `warning_power_failure`, `warning_low_battery`, `warning_ups_failed`, `warning_on_battery`, `warning_battery_test_in_progress`, `warning_bypass_active`, `warning_communication_lost`, `warning_going_shutdown`, `warning_overtemperature`, `warning_overload`, `warning_epo_active`, `warning_main_neutral_loss`, `warning_main_phase_error`, `warning_site_fault`, `warning_bypass_abnormal`, `warning_bypass_phase_error`, `warning_battery_open`, `warning_battery_overcharge`, `warning_overload_warning`, `warning_fan_lock`, `warning_maintain_cover_open`, `warning_charger_fault`.

Fault bits use the `problem` device class. Informational bits such as `warning_on_battery` keep their boolean meaning and are not falsely classified as faults.

The confirmed single-phase model creates **56 entities**. On a device reporting additional phases, phase S/T entities are created automatically; optional readings that the device does not provide remain unavailable. Separate config entries have independent devices, coordinators and connections.

### Existing dashboards and automations

After a new installation, use the new `sensor.powerwalker_ups_*` and `binary_sensor.powerwalker_ups_*` entities in dashboards and automations and update them through the Home Assistant UI. Installing the integration does not rename, adopt or delete entities belonging to any other integration. The supplied card can discover these entities or accept explicit alternatives in its configuration.

## Diagnostics and troubleshooting

**Settings → Devices & services → PowerWalker UPS → Diagnostics** downloads JSON containing domain/version, entry ID/title, connection settings, last update result/error, failure count, last successful timestamp, static-cache state, block names and both decoded and raw register data. It contains no credentials.

| Symptom | What to check |
|---|---|
| `cannot_connect` or `timeout` | From a LAN host run `nc -vz <UPS-IP> 502`; check VLAN/firewall, network module and whether another Modbus master is exhausting connections |
| `invalid_unit_id` | Confirm Unit ID (default `1`); some gateways report a wrong Unit ID as timeout |
| `unsupported_device` | Diagnostics or setup probe must report `PHOENIXTEC` / `RT 1.5K`; do not force another model |
| `missing_registers` | A required block was short or rejected; confirm model, firmware and gateway register mapping |
| Entities became `unavailable` | Check last error in integration diagnostics, UPS reachability and polling interval; the next poll reconnects |
| Expected entities are absent | Confirm this entry is loaded and inspect this device. Entities with legacy `sensor.ups_*` IDs belong to a different integration |

Never use Modbus write tools for troubleshooting this integration. Only read-only FC3 is supported.

## Update and removal

- **Update:** install the new version from Marketplace (or replace the `custom_components/powerwalker_ups` directory manually), then restart Home Assistant. Config-entry schema version 1 minor 1 and the unique-ID format remain compatible with 1.x/2.x installations.
- **Remove:** first update or remove dashboards and automations that consume its entities. Delete the integration entry in Home Assistant, uninstall it from Marketplace (or remove its directory), and restart Home Assistant if requested. Removing the integration does not delete Recorder history by itself.
- Historical recorder statistics remain in Home Assistant's database under their original entity IDs; the integration does not migrate or purge them. Back up Home Assistant before major upgrades.

## Compatibility and limitations

- Confirmed hardware: **PowerWalker VFI 1500 ICT IoT** only. No other model or physical three-phase device is claimed tested.
- Tested development/runtime versions: Home Assistant 2026.10.4 harness and pymodbus 3.13.1. Production 2.0.0 used Home Assistant 2026.12.3; the 2.1.0 candidate is not deployed to production by its preparation.
- Intended for trusted LANs. Modbus TCP has no encryption or authentication; do not expose port 502 to the internet.
- The optional [PowerWalker UPS Card](https://github.com/marcpst/powerwalker-ups-card) is a separate project. This integration has no runtime dependency on it, on any theme or on WANAS.
- MIT license — see [LICENSE](LICENSE).
