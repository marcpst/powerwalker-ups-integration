# PowerWalker UPS Integration

A self-contained, read-only Home Assistant integration for the **PowerWalker VFI 1500 ICT IoT** UPS over Modbus TCP. It creates its own device and entities under the `powerwalker_ups` domain and does not modify Home Assistant’s built-in `modbus` or `ups` integrations.

## Supported hardware

- **PowerWalker VFI 1500 ICT IoT** over Modbus TCP.
- Confirmed identity: manufacturer `PHOENIXTEC`, raw protocol model `RT 1.5K`.
- Other models are rejected until their register maps are confirmed.

## Requirements

- Home Assistant 2026.10.0 or newer.
- Network access from Home Assistant to the UPS Modbus TCP port, normally port `502`, Unit ID `1`.
- The Python dependency `pymodbus>=3.13.1` is installed by Home Assistant from the integration manifest.
- Use a trusted LAN or VLAN. Do not expose Modbus TCP to the internet.
- The optional [PowerWalker UPS Card](https://github.com/marcpst/powerwalker-ups-card) provides a dashboard UI. The integration works without it.

## Installation

### Home Assistant Marketplace

1. Open **Settings → Marketplace → Add from link**.
2. Enter `https://github.com/marcpst/powerwalker-ups-integration`.
3. Install **PowerWalker UPS** and restart Home Assistant if requested.
4. Open **Settings → Devices & services → Add integration → PowerWalker UPS**.

The repository keeps `hacs.json` as repository metadata; HACS is not required.

### Manual installation

Copy only `custom_components/powerwalker_ups/` to `/config/custom_components/powerwalker_ups/` and restart Home Assistant. Do not copy repository tests, scripts or other development files into `custom_components`.

## Connection configuration

Enter the UPS network address and Modbus endpoint in the integration setup form:

| Field | Default | Description |
|---|---:|---|
| Host | required | IPv4/IPv6 address or hostname of the UPS network module |
| Port | `502` | Modbus TCP port |
| Unit ID | `1` | Modbus unit identifier |

The integration checks the connection and supported device identity before creating an entry. A DHCP reservation or static address is recommended. The polling interval can be changed in the integration options; the default is `15` seconds.

## Features and entities

- Read-only Modbus TCP communication using holding-register reads only.
- One device per UPS with stable, language-independent entity IDs.
- Automatic recovery after a temporary connection failure or Home Assistant restart.
- Configurable polling interval and downloadable diagnostics.
- No cloud service, vendor account, YAML package or template sensor is required.

Entities use the prefixes `sensor.powerwalker_ups_` and `binary_sensor.powerwalker_ups_`.

### Sensors

- **Device and state:** `manufacturer`, `model`, `firmware`, `serial_number`, `mode`, `topology`, `input_source`, `input_phases`, `output_phases`, `bypass_phases`, `battery_cells`, `abm_status`.
- **Battery:** `battery_level`, `battery_status`, `battery_test_result`, `battery_runtime`, `battery_voltage_positive`, `battery_voltage_negative`, `temperature`.
- **Electrical:** `input_frequency`, `bypass_frequency`, `bypass_voltage`, `rated_apparent_power`, `rated_active_power`, `nominal_output_voltage`, `nominal_output_frequency`, `load_segment_count`.
- **Per reported phase (`_r`, `_s`, `_t`):** `input_voltage`, `output_voltage`, `output_current`, `output_real_power`, `output_apparent_power`, `output_load`.

A register returning `0xFFFF`, a malformed value or an unreachable device is reported as unavailable and never converted to zero.

### Binary sensors

- `load_segment_supported`.
- Warning bits such as `warning_power_failure`, `warning_low_battery`, `warning_on_battery`, `warning_battery_test_in_progress`, `warning_bypass_active`, `warning_communication_lost`, `warning_overtemperature`, `warning_overload`, `warning_battery_open`, `warning_fan_lock` and `warning_charger_fault`.

The integration is read-only. It exposes no service or entity that starts a battery test, changes UPS settings, switches outlets or shuts down the UPS.

## Diagnostics and troubleshooting

Open **Settings → Devices & services → PowerWalker UPS → Diagnostics** for a downloadable JSON report containing device identity, connection settings, last update status and decoded/raw register data. It contains no passwords or API tokens.

- `cannot_connect` / `timeout`: check network reachability, firewall/VLAN rules, port and Unit ID.
- `unsupported_device`: only the confirmed model is accepted; do not force an unverified register map.
- `missing_registers` or `invalid_response`: check the network module, firmware and register mapping.
- Entities unavailable: inspect diagnostics and UPS reachability; polling reconnects automatically.

Never send Modbus writes to diagnose this integration.

## License

MIT — see [LICENSE](LICENSE).
