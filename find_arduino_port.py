#!/usr/bin/env python3
"""
Helper script to find Arduino serial port
"""
import serial.tools.list_ports

def find_arduino_port():
    """Find Arduino port by checking common identifiers"""
    ports = serial.tools.list_ports.comports()
    
    # Common Arduino identifiers
    arduino_keywords = ['arduino', 'usbmodem', 'ch340', 'ch341', 'ft232', 'cp210']
    
    print("🔍 Scanning for Arduino devices...\n")
    
    found_ports = []
    for port in ports:
        port_info = f"{port.device} - {port.description}"
        print(f"  Found: {port_info}")
        
        # Check if it looks like an Arduino
        description_lower = port.description.lower()
        if any(keyword in description_lower for keyword in arduino_keywords):
            found_ports.append(port.device)
            print(f"    ✅ Likely Arduino port!")
    
    print()
    
    if found_ports:
        if len(found_ports) == 1:
            print(f"✅ Arduino found at: {found_ports[0]}")
            return found_ports[0]
        else:
            print(f"⚠️  Multiple possible Arduino ports found:")
            for i, port in enumerate(found_ports, 1):
                print(f"   {i}. {port}")
            print(f"\nUsing first one: {found_ports[0]}")
            return found_ports[0]
    else:
        print("❌ No Arduino device found.")
        print("\nAvailable ports:")
        for port in ports:
            print(f"  - {port.device}: {port.description}")
        return None

if __name__ == "__main__":
    port = find_arduino_port()
    if port:
        print(f"\n📝 Update SERIAL_PORT in arduino_api.py to: {port}")

