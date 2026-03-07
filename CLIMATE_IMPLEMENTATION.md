# HomeSeer Climate Platform Implementation

This document describes the climate (thermostat) support in the HomeSeer integration for Home Assistant.

## Overview

The climate platform automatically detects and groups HomeSeer thermostat components into unified climate entities. Each thermostat location creates a single climate entity with full temperature and HVAC mode control.

## Features

### Automatic Detection

- Detects thermostat components by device name patterns
- Groups related devices by location (`location2_location`)
- Creates one climate entity per thermostat location
- Requires at least one setpoint device to create a climate entity

### Supported Components

| Component Type | Detection Patterns | Purpose |
|---|---|---|
| **Heating Setpoint** | "setpoint"/"set point" + "heat", no "energy" | Target heating temperature (home preset) |
| **Cooling Setpoint** | "setpoint"/"set point" + "cool", no "energy" | Target cooling temperature (home preset) |
| **Energy Save Heating Setpoint** | "setpoint"/"set point" + "heat" + "energy" | Target heating temperature (eco preset) |
| **Energy Save Cooling Setpoint** | "setpoint"/"set point" + "cool" + "energy" | Target cooling temperature (eco preset) |
| **Operating Mode** | "operating mode", "system mode", "mode" | HVAC mode (Heat/Cool/Auto/Off) |
| **Fan Mode** | "fan mode", "fan" | Fan control (Auto/On/etc.) |
| **Temperature** | "temperature", "temp" + HVAC context | Current temperature sensor |
| **Operating State** | "operating state" | Current HVAC action |
| **Fan State** | "fan state" | Current fan status |
| **Humidity** | "humidity" + HVAC context | Current humidity sensor |
| **Battery** | "battery" | Battery level for wireless units |

### Climate Entity Features

- **Temperature Control**: Single or dual setpoint (heating/cooling)
- **HVAC Modes**: Off, Heat, Cool, Heat/Cool (Auto), Fan Only
- **Preset Modes**: Home (primary setpoints) and Eco (energy save setpoints), if energy save devices are detected
- **Fan Modes**: Dynamic list from HomeSeer control pairs
- **Current Temperature**: From temperature sensor component
- **Current Humidity**: From humidity sensor component (if available)
- **HVAC Action**: Heating/Cooling/Idle status from operating state
- **Battery Level**: Displayed in extra state attributes

## Implementation Details

### Device Grouping

Devices are grouped by location using the pattern `{location2}_{location}`:

```txt
Basement_Office → "Basement Office Thermostat"
Upstairs_Master Bedroom → "Upstairs Master Bedroom Thermostat"
```

### Control Methods

- **Temperature**: Uses `control_device_by_value` with integer temperature values
- **HVAC/Fan Modes**: Uses control pairs fetched from HomeSeer API
- **Mode Selection**: Matches control pair labels (case-insensitive)

### Temperature Behavior

- **Single Mode**: Sets appropriate setpoint based on current HVAC mode
- **Dual Mode**: Supports separate high/low temperature ranges
- **Fallback**: Prefers heating setpoint, then cooling setpoint
- **Units**: Fahrenheit only (45-95°F range, 1° steps)
- **Preset-aware**: All temperature reads and writes use the active preset's setpoint pair (home = primary, eco = energy save)

### Control Pair Integration

The integration fetches control pairs for mode devices during setup:

- Fan mode control pairs provide available fan speeds/modes
- Operating mode control pairs provide HVAC mode options
- Control values are cached for efficient operation

## Configuration

No additional configuration required. The integration automatically:

1. Detects thermostat components during device discovery
2. Groups components by location
3. Fetches control pairs for mode devices
4. Creates climate entities for each thermostat location

## Example Setup

For a typical Z-Wave thermostat in "Basement Office":

**HomeSeer Devices:**

- Cooling Setpoint (ref 191)
- Heating Setpoint (ref 190)
- Fan Mode (ref 186)
- Operating Mode (ref 188)
- Temperature (ref 184)

**Result:**

- Climate entity: "Basement Office Thermostat"
- Features: Dual setpoint, HVAC modes, fan control
- Current temperature from sensor device

## Troubleshooting

### No Climate Entities Created

- Ensure at least one setpoint device exists per location
- Check device names match detection patterns
- Verify devices are in same location2/location

### Missing Features

- **No fan control**: Fan Mode device not detected or no control pairs
- **No mode switching**: Operating Mode device not detected
- **No current temperature**: Temperature sensor not detected

### Testing Detection

Run the test script to verify device detection:

```bash
python3 test_thermostat_detection.py
```

## Limitations

- **Temperature Units**: Fahrenheit only
- **Naming Dependency**: Relies on HomeSeer device naming conventions
- **Control Pairs**: Requires properly configured control pairs in HomeSeer
- **Single Instance**: One climate entity per location (no multi-zone support)

## Future Enhancements

- Celsius temperature support
- Multi-zone thermostat support
- Enhanced error handling for missing control pairs
- Support for additional thermostat manufacturers
