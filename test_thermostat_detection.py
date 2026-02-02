#!/usr/bin/env python3
"""
Test script to check HomeSeer thermostat detection.
Run this to see which devices would be detected as thermostat components.
"""

def is_thermostat_component(device_name):
    """Check if device is a thermostat component based on name patterns."""
    device_name_lower = device_name.lower()
    
    # Specific thermostat component patterns from your HomeSeer setup
    setpoint_patterns = ["setpoint", "set point"]
    fan_patterns = ["fan mode", "fan"]
    mode_patterns = ["operating mode", "system mode", "mode"]
    temp_patterns = ["temperature", "temp"]
    
    # Check for setpoint devices (most reliable indicator)
    if any(pattern in device_name_lower for pattern in setpoint_patterns):
        return True
        
    # Check for fan mode devices
    if any(pattern in device_name_lower for pattern in fan_patterns):
        # Additional check to avoid false positives (like ceiling fans)
        hvac_context = any(word in device_name_lower for word in 
                         ["heating", "cooling", "hvac", "thermostat", "climate"])
        return hvac_context or "mode" in device_name_lower
        
    # Check for operating/system mode devices (common in thermostats)
    if any(pattern in device_name_lower for pattern in mode_patterns):
        return True  # Operating mode is almost always thermostat-related
        
    # Check for temperature sensors that might be part of thermostat
    if any(pattern in device_name_lower for pattern in temp_patterns):
        hvac_context = any(word in device_name_lower for word in 
                         ["heating", "cooling", "hvac", "thermostat", "climate"])
        return hvac_context
        
    # Explicit thermostat naming
    return "thermostat" in device_name_lower

def test_thermostat_detection():
    """Test thermostat component detection with various device names."""
    
    # Test devices based on your actual HomeSeer system
    test_devices = [
        # Basement Office Thermostat
        ("Cooling  Setpoint", 191),
        ("Heating  Setpoint", 190), 
        ("Fan Mode", 186),
        ("Mode", 188),
        ("Temperature", 184),
        ("Thermostat", 181),
        
        # Main Family Room Thermostat  
        ("Cooling  Setpoint", 78),
        ("Heating  Setpoint", 77),
        ("Fan Mode", 73),
        ("Mode", 75),
        ("Temperature", 72),
        ("Thermostat", 71),
        
        # Upstairs Master Bedroom Thermostat
        ("Cooling  Setpoint", 178),
        ("Heating  Setpoint", 177),
        ("Fan Mode", 173),
        ("Mode", 175),
        ("Temperature", 171),
        ("Thermostat", 168),
        
        # Non-thermostat devices (should NOT be detected)
        ("Garage Lights", 22),
        ("Sofa Lamp", 9),
        ("Kitchen Lights", 130),
        ("Sensor Temperature", 86),  # This is a motion sensor temp, not thermostat
    ]
    
    print("Testing thermostat component detection:")
    print("=" * 50)
    
    climate_devices = []
    for device_name, ref in test_devices:
        is_thermostat = is_thermostat_component(device_name)
        status = "✓ DETECTED" if is_thermostat else "✗ not detected"
        print(f"{device_name:25} (ref {ref:3}) - {status}")
        
        if is_thermostat:
            climate_devices.append((device_name, ref))
    
    print("\n" + "=" * 50)
    print("Devices that would be assigned to climate platform:")
    
    if climate_devices:
        for device_name, ref in climate_devices:
            print(f"  - {device_name} (ref {ref})")
    else:
        print("  No devices detected as thermostat components!")
    
    return climate_devices

if __name__ == "__main__":
    test_thermostat_detection()
