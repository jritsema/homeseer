"""Support for HomeSeer climate devices."""
import logging
from typing import Any, Dict, List, Optional

from homeassistant.components.climate import (
    PRESET_ECO,
    PRESET_HOME,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import DOMAIN
from .homeseer import HomeSeerBridge, HomeSeerEntity

_LOGGER = logging.getLogger(__name__)

# Temperature limits
MIN_TEMP = 45
MAX_TEMP = 95
TEMP_STEP = 1.0

# Thermostat component name patterns - maps component type to search patterns
COMPONENT_PATTERNS = {
    "heating_setpoint": (["setpoint", "set point"], lambda name: "heat" in name and "energy" not in name),
    "cooling_setpoint": (["setpoint", "set point"], lambda name: "cool" in name and "energy" not in name),
    "energy_save_heating_setpoint": (["setpoint", "set point"], lambda name: "heat" in name and "energy" in name),
    "energy_save_cooling_setpoint": (["setpoint", "set point"], lambda name: "cool" in name and "energy" in name),
    "fan_state": (["fan state"], None),
    "fan_mode": (["fan mode", "fan"], None),
    "operating_state": (["operating state"], None),
    "operating_mode": (["operating mode", "mode", "system mode"], None),
    "temperature": (["temperature", "temp"], None),
    "humidity": (["humidity"], None),
    "battery": (["battery"], None),
}

# HVAC mode mapping
HVAC_MODE_MAP = {
    "off": HVACMode.OFF,
    "heat": HVACMode.HEAT,
    "cool": HVACMode.COOL,
    "auto": HVACMode.HEAT_COOL,
    "fan": HVACMode.FAN_ONLY,
}

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType = None,
) -> None:
    """Set up HomeSeer climate devices."""
    bridge: HomeSeerBridge = hass.data[DOMAIN]

    # Group thermostat components by location
    thermostat_groups = _group_thermostat_devices(bridge.devices["climate"])

    # Fetch control pairs for all devices that need them
    await _fetch_control_pairs(bridge, thermostat_groups)

    entities = []
    for location_key, components in thermostat_groups.items():
        entities.append(HomeSeerClimate(bridge, components, location_key))

    async_add_entities(entities)

async def _fetch_device_control_pairs(
    device, base_url: str, session, auth, device_type: str
) -> None:
    """Fetch control pairs for a single device."""
    try:
        url = f"{base_url}?request=getcontrol2&ref={device.ref}"
        async with session.get(url, auth=auth) as response:
            if response.status == 200:
                data = await response.json()
                if data and "Devices" in data and data["Devices"]:
                    device_data = data["Devices"][0]
                    if "ControlPairs" in device_data:
                        device._control_pairs = device_data["ControlPairs"]
    except Exception as e:
        _LOGGER.warning(
            f"Failed to fetch control pairs for {device_type} device {device.ref}: {e}"
        )


async def _fetch_control_pairs(
    bridge: HomeSeerBridge, thermostat_groups: Dict[str, Dict[str, Any]]
) -> None:
    """Fetch control pairs for fan mode and operating mode devices."""
    base_url = f"http://{bridge._host}:{bridge._http_port}/JSON"
    auth = None
    if bridge._username and bridge._password:
        from aiohttp import BasicAuth
        auth = BasicAuth(bridge._username, bridge._password)

    for components in thermostat_groups.values():
        # Fetch control pairs for devices that need them
        for device_type in ["fan_mode", "operating_mode"]:
            device = components.get(device_type)
            if device:
                await _fetch_device_control_pairs(
                    device, base_url, bridge._session, auth, device_type
                )


def _create_empty_component_group(device) -> Dict[str, Any]:
    """Create an empty component group with device location info."""
    return {
        "location": device.location,
        "location2": device.location2,
        **{component_type: None for component_type in COMPONENT_PATTERNS.keys()},
    }


def _categorize_device(device, groups: Dict, location_key: str) -> None:
    """Categorize a device into the appropriate component type."""
    device_name_lower = device.name.lower()

    for component_type, (patterns, extra_check) in COMPONENT_PATTERNS.items():
        if any(pattern in device_name_lower for pattern in patterns):
            # Apply extra check if provided (e.g., checking for "heat" or "cool")
            if extra_check is None or extra_check(device_name_lower):
                groups[location_key][component_type] = device
                return  # Device categorized, exit early


def _group_thermostat_devices(devices: List) -> Dict[str, Dict[str, Any]]:
    """Group thermostat devices by location."""
    groups = {}

    for device in devices:
        location_key = f"{device.location2}_{device.location}".replace(" ", "_").lower()

        if location_key not in groups:
            groups[location_key] = _create_empty_component_group(device)

        _categorize_device(device, groups, location_key)

    # Only return groups that have at least one setpoint device
    return {
        k: v
        for k, v in groups.items()
        if v["heating_setpoint"] or v["cooling_setpoint"]
    }

class HomeSeerClimate(HomeSeerEntity, ClimateEntity):
    """Representation of a HomeSeer climate device."""

    def __init__(self, bridge: HomeSeerBridge, components: Dict[str, Any], location_key: str):
        """Initialize the climate device."""
        # Use the first available setpoint device as the primary device
        primary_device = components["heating_setpoint"] or components["cooling_setpoint"]
        super().__init__(primary_device, bridge)
        
        self._components = components
        self._location_key = location_key
        self._attr_name = f"{components['location2']} {components['location']} Thermostat"
        self._attr_unique_id = f"{bridge.namespace}_{location_key}_climate"
        self._preset = PRESET_HOME

    @property
    def name(self) -> str:
        """Return the name of the climate device."""
        return self._attr_name

    @property
    def unique_id(self) -> str:
        """Return the unique ID of the climate device."""
        return self._attr_unique_id

    async def async_added_to_hass(self) -> None:
        """Register update callbacks for all component devices."""
        await super().async_added_to_hass()

        # Register callbacks for all other component devices
        for component_name, device in self._components.items():
            if device and device != self._device and hasattr(device, 'register_update_callback'):
                device.register_update_callback(self.async_schedule_update_ha_state)

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Return the list of supported features."""
        features = ClimateEntityFeature(0)

        # Support dual setpoint if both heating and cooling are available
        if self._components["heating_setpoint"] and self._components["cooling_setpoint"]:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE_RANGE
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        elif self._components["heating_setpoint"] or self._components["cooling_setpoint"]:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE

        if self._components["fan_mode"]:
            features |= ClimateEntityFeature.FAN_MODE

        # Support turn on/off if operating mode is available
        if self._components["operating_mode"]:
            features |= ClimateEntityFeature.TURN_ON
            features |= ClimateEntityFeature.TURN_OFF

        if self._components["energy_save_heating_setpoint"] or self._components["energy_save_cooling_setpoint"]:
            features |= ClimateEntityFeature.PRESET_MODE

        return features

    @property
    def temperature_unit(self) -> str:
        """Return the unit of measurement."""
        return UnitOfTemperature.FAHRENHEIT

    def _get_component(self, component_type: str):
        """Get a component by type, returns None if not available."""
        return self._components.get(component_type)

    def _get_component_value(self, component_type: str, value_type=float):
        """Get a component's value, returns None if component not available."""
        component = self._get_component(component_type)
        if component:
            return value_type(component.value)
        return None

    def _get_component_status(self, component_type: str) -> Optional[str]:
        """Get a component's status string, returns None if component not available."""
        component = self._get_component(component_type)
        return component.status if component else None

    def _active_heating_slot(self) -> str:
        """Return the active heating setpoint component key based on preset."""
        if self._preset == PRESET_ECO:
            return "energy_save_heating_setpoint"
        return "heating_setpoint"

    def _active_cooling_slot(self) -> str:
        """Return the active cooling setpoint component key based on preset."""
        if self._preset == PRESET_ECO:
            return "energy_save_cooling_setpoint"
        return "cooling_setpoint"

    @property
    def preset_mode(self) -> Optional[str]:
        """Return current preset mode."""
        return self._preset

    @property
    def preset_modes(self) -> Optional[List[str]]:
        """Return available preset modes."""
        if self._components["energy_save_heating_setpoint"] or self._components["energy_save_cooling_setpoint"]:
            return [PRESET_HOME, PRESET_ECO]
        return None

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set new preset mode."""
        self._preset = preset_mode
        self.async_schedule_update_ha_state()

    @property
    def min_temp(self) -> float:
        """Return the minimum temperature."""
        return MIN_TEMP

    @property
    def max_temp(self) -> float:
        """Return the maximum temperature."""
        return MAX_TEMP

    @property
    def target_temperature_step(self) -> float:
        """Return the supported step of target temperature."""
        return TEMP_STEP

    @property
    def current_temperature(self) -> Optional[float]:
        """Return the current temperature."""
        return self._get_component_value("temperature", float)

    @property
    def current_humidity(self) -> Optional[int]:
        """Return the current humidity."""
        return self._get_component_value("humidity", int)

    @property
    def target_temperature(self) -> Optional[float]:
        """Return the temperature we try to reach."""
        mode = self.hvac_mode

        # Return the active setpoint based on current mode
        if mode == HVACMode.HEAT:
            return self._get_component_value(self._active_heating_slot(), float)
        elif mode == HVACMode.COOL:
            return self._get_component_value(self._active_cooling_slot(), float)

        # Fallback: prefer heating setpoint, then cooling
        return (
            self._get_component_value(self._active_heating_slot(), float)
            or self._get_component_value(self._active_cooling_slot(), float)
        )

    @property
    def target_temperature_high(self) -> Optional[float]:
        """Return the upper bound target temperature (used in HEAT_COOL mode)."""
        if self.hvac_mode == HVACMode.HEAT_COOL:
            return self._get_component_value(self._active_cooling_slot(), float)
        return None

    @property
    def target_temperature_low(self) -> Optional[float]:
        """Return the lower bound target temperature (used in HEAT_COOL mode)."""
        if self.hvac_mode == HVACMode.HEAT_COOL:
            return self._get_component_value(self._active_heating_slot(), float)
        return None

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current operation mode."""
        mode_status = self._get_component_status("operating_mode")
        if mode_status:
            return HVAC_MODE_MAP.get(mode_status.lower(), HVACMode.OFF)
        return HVACMode.OFF

    @property
    def hvac_action(self) -> Optional[HVACAction]:
        """Return the current running hvac operation."""
        state_status = self._get_component_status("operating_state")
        if not state_status:
            return None

        state_value = state_status.lower()
        if "heat" in state_value:
            return HVACAction.HEATING
        elif "cool" in state_value:
            return HVACAction.COOLING
        elif "idle" in state_value or "off" in state_value:
            return HVACAction.IDLE
        return None

    @property
    def hvac_modes(self) -> List[HVACMode]:
        """Return the list of available operation modes."""
        modes = [HVACMode.OFF]
        
        if self._components["heating_setpoint"]:
            modes.append(HVACMode.HEAT)
        if self._components["cooling_setpoint"]:
            modes.append(HVACMode.COOL)
        if self._components["heating_setpoint"] and self._components["cooling_setpoint"]:
            modes.append(HVACMode.HEAT_COOL)
        if self._components["fan_mode"]:
            modes.append(HVACMode.FAN_ONLY)
            
        return modes

    @property
    def fan_mode(self) -> Optional[str]:
        """Return the fan setting."""
        return self._get_component_status("fan_mode")

    @property
    def extra_state_attributes(self) -> Dict[str, Any]:
        """Return entity specific state attributes."""
        attrs = {}

        fan_state = self._get_component_status("fan_state")
        if fan_state:
            attrs["fan_state"] = fan_state

        battery_level = self._get_component_value("battery", int)
        if battery_level:
            attrs["battery_level"] = battery_level

        return attrs

    @property
    def fan_modes(self) -> Optional[List[str]]:
        """Return the list of available fan modes."""
        fan_device = self._components["fan_mode"]
        if not fan_device:
            return None

        # Check for cached control pairs
        if hasattr(fan_device, '_control_pairs') and fan_device._control_pairs:
            return [cp["Label"] for cp in fan_device._control_pairs]

        return None

    async def _set_component_value(self, component_type: str, value: int) -> None:
        """Set a component's value via the HomeSeer API."""
        component = self._get_component(component_type)
        if component:
            await self._bridge.api.control_device_by_value(component.ref, value)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature."""
        # Handle dual setpoint mode (target_temperature_high/low)
        temp_high = kwargs.get("target_temperature_high")
        temp_low = kwargs.get("target_temperature_low")

        if temp_high is not None:
            await self._set_component_value(self._active_cooling_slot(), int(temp_high))

        if temp_low is not None:
            await self._set_component_value(self._active_heating_slot(), int(temp_low))

        # Handle single setpoint mode
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return

        temp_int = int(temperature)

        # Determine which setpoint to set based on current mode
        if self.hvac_mode == HVACMode.HEAT:
            await self._set_component_value(self._active_heating_slot(), temp_int)
        elif self.hvac_mode == HVACMode.COOL:
            await self._set_component_value(self._active_cooling_slot(), temp_int)
        # Fallback: prefer heating, then cooling
        elif self._get_component(self._active_heating_slot()):
            await self._set_component_value(self._active_heating_slot(), temp_int)
        else:
            await self._set_component_value(self._active_cooling_slot(), temp_int)

    async def _set_mode_by_label(self, component_type: str, target_label: str) -> bool:
        """Set a mode by finding and applying the matching control pair label.

        Returns True if the mode was set, False otherwise.
        """
        device = self._get_component(component_type)
        if not device:
            return False

        # Check for cached control pairs
        if not hasattr(device, "_control_pairs") or not device._control_pairs:
            return False

        # Find and apply the matching control pair
        target_label_lower = target_label.lower()
        for control_pair in device._control_pairs:
            if control_pair["Label"].lower() == target_label_lower:
                await self._bridge.api.control_device_by_value(
                    device.ref, control_pair["ControlValue"]
                )
                return True

        return False

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target hvac mode."""
        # Map HA HVAC mode to HomeSeer mode label
        mode_map = {v: k for k, v in HVAC_MODE_MAP.items()}
        homeseer_mode = mode_map.get(hvac_mode, "")

        if homeseer_mode:
            await self._set_mode_by_label("operating_mode", homeseer_mode)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set new target fan mode."""
        await self._set_mode_by_label("fan_mode", fan_mode)

    async def async_turn_on(self) -> None:
        """Turn the entity on."""
        # Turn on means setting to the last active mode or heat mode
        # If we have heating capability, default to heat, otherwise cool
        if self._components["heating_setpoint"]:
            await self.async_set_hvac_mode(HVACMode.HEAT)
        elif self._components["cooling_setpoint"]:
            await self.async_set_hvac_mode(HVACMode.COOL)

    async def async_turn_off(self) -> None:
        """Turn the entity off."""
        await self.async_set_hvac_mode(HVACMode.OFF)
