import serial
import serial.tools.list_ports
import json
import time
import threading
import requests
import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import uvicorn

# Load environment variables from .env file
load_dotenv()

# ---------- CONFIG ----------
# Try to auto-detect Arduino port, or set manually
SERIAL_PORT = None  # Will be auto-detected, or set manually like "/dev/cu.usbmodem213201"
BAUD = 9600

# Grafana Loki Configuration (loaded from .env file)
LOKI_URL = os.getenv("LOKI_URL", "https://logs-prod-021.grafana.net/loki/api/v1/push")
LOKI_USERNAME = os.getenv("LOKI_USERNAME")
LOKI_PASSWORD = os.getenv("LOKI_PASSWORD")
SEND_TO_LOKI = os.getenv("SEND_TO_LOKI", "True").lower() == "true"  # Set to False to disable Grafana logging

# Validate required environment variables
if SEND_TO_LOKI and (not LOKI_USERNAME or not LOKI_PASSWORD):
    print("⚠️  Warning: LOKI_USERNAME or LOKI_PASSWORD not set in .env file. Grafana logging will be disabled.")
    SEND_TO_LOKI = False
# ----------------------------

def find_arduino_port():
    """Auto-detect Arduino port"""
    ports = serial.tools.list_ports.comports()
    arduino_keywords = ['arduino', 'usbmodem', 'ch340', 'ch341', 'ft232', 'cp210']
    
    for port in ports:
        # Check both description and device name
        description_lower = port.description.lower() if port.description else ""
        device_lower = port.device.lower()
        
        # Check if any keyword matches description or device name
        if any(keyword in description_lower or keyword in device_lower for keyword in arduino_keywords):
            print(f"✅ Auto-detected Arduino at: {port.device}")
            return port.device
    
    # If no Arduino found, list available ports
    print("⚠️  No Arduino auto-detected. Available ports:")
    for port in ports:
        print(f"   - {port.device}: {port.description or 'n/a'}")
    return None

app = FastAPI()

# Allow local index.html to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variable to store latest reading
latest_reading = {
    "temp": None,
    "humidity": None,
    "timestamp": None,
    "error": None
}

# Lock for thread-safe access
reading_lock = threading.Lock()

# Grafana Loki push statistics
loki_stats = {
    "sent": 0,
    "failed": 0,
    "last_error": None
}

def push_to_loki(payload_json):
    """Push data to Grafana Loki"""
    if not SEND_TO_LOKI:
        return
    
    try:
        ts_ns = str(int(time.time() * 1e9))
        data = {
            "streams": [
                {
                    "stream": {"job": "arduino_dht", "device": "uno"},
                    "values": [[ts_ns, payload_json]],
                }
            ]
        }
        
        r = requests.post(
            LOKI_URL,
            auth=(LOKI_USERNAME, LOKI_PASSWORD),
            headers={"Content-Type": "application/json"},
            data=json.dumps(data),
            timeout=5,
        )
        
        if r.status_code == 204:
            loki_stats["sent"] += 1
            return True
        else:
            loki_stats["failed"] += 1
            loki_stats["last_error"] = f"HTTP {r.status_code}: {r.text}"
            print(f"⚠️ Loki push failed: {r.status_code} - {r.text}")
            return False
            
    except Exception as e:
        loki_stats["failed"] += 1
        loki_stats["last_error"] = str(e)
        print(f"⚠️ Loki push error: {e}")
        return False

def read_arduino_serial():
    """Read data from Arduino serial port in a separate thread"""
    global latest_reading, SERIAL_PORT
    
    # Auto-detect port if not set
    if SERIAL_PORT is None:
        SERIAL_PORT = find_arduino_port()
        if SERIAL_PORT is None:
            with reading_lock:
                latest_reading["error"] = "Arduino port not found. Please set SERIAL_PORT manually or connect Arduino."
            print("❌ Arduino port not found. Please check connection or set SERIAL_PORT manually.")
            return
    
    ser = None
    while True:
        try:
            # Try to open serial port
            if ser is None or not ser.is_open:
                ser = serial.Serial(SERIAL_PORT, BAUD, timeout=2)
                print(f"✅ Connected to Arduino on {SERIAL_PORT}")
            
            # Read line from serial
            line = ser.readline().decode("utf-8", "ignore").strip()
            
            if not line:
                continue
            
            # Parse JSON
            try:
                data = json.loads(line)
                temp = data.get("temp")
                humidity = data.get("humidity")
                
                if temp is not None and humidity is not None:
                    # Store reading
                    with reading_lock:
                        latest_reading = {
                            "temp": float(temp),
                            "humidity": float(humidity),
                            "timestamp": datetime.now().isoformat(),
                            "error": None
                        }
                    
                    # Send to Grafana Loki
                    if push_to_loki(line):
                        print(f"📊 Reading: Temp={temp}°C, Humidity={humidity}% → Sent to Grafana")
                    else:
                        print(f"📊 Reading: Temp={temp}°C, Humidity={humidity}% (Grafana push failed)")
                else:
                    print(f"⚠️ Invalid data format: {line}")
                    
            except json.JSONDecodeError as e:
                print(f"⚠️ Failed to parse JSON: {line} - {e}")
                continue
                
        except serial.SerialException as e:
            with reading_lock:
                latest_reading["error"] = f"Serial connection error: {str(e)}"
            print(f"❌ Serial error: {e}")
            if ser and ser.is_open:
                ser.close()
            ser = None
            time.sleep(5)  # Wait before retrying
            
        except Exception as e:
            with reading_lock:
                latest_reading["error"] = f"Unexpected error: {str(e)}"
            print(f"❌ Error: {e}")
            if ser and ser.is_open:
                ser.close()
            ser = None
            time.sleep(5)  # Wait before retrying

@app.get("/api/current")
def current_reading():
    """Get the latest reading from Arduino"""
    with reading_lock:
        if latest_reading["error"]:
            return {
                "status": "error",
                "message": latest_reading["error"]
            }
        
        if latest_reading["temp"] is None or latest_reading["humidity"] is None:
            return {
                "status": "error",
                "message": "No data received from Arduino yet. Make sure Arduino is connected and sending data."
            }
        
        return {
            "status": "ok",
            "temp": latest_reading["temp"],
            "humidity": latest_reading["humidity"],
            "timestamp": latest_reading["timestamp"]
        }

@app.get("/api/status")
def status():
    """Get connection status"""
    with reading_lock:
        return {
            "connected": latest_reading["temp"] is not None,
            "error": latest_reading["error"],
            "last_update": latest_reading["timestamp"],
            "grafana": {
                "enabled": SEND_TO_LOKI,
                "sent": loki_stats["sent"],
                "failed": loki_stats["failed"],
                "last_error": loki_stats["last_error"]
            }
        }

if __name__ == "__main__":
    print("=" * 60)
    print("🌱 Smart Micro-Climate Monitor - Arduino API Server")
    print("=" * 60)
    print()
    
    # Start serial reader in background thread
    serial_thread = threading.Thread(target=read_arduino_serial, daemon=True)
    serial_thread.start()
    
    # Give serial thread a moment to detect port
    time.sleep(1)
    
    print()
    print("🚀 Starting API server on http://0.0.0.0:8000")
    print("🌐 API endpoint: http://localhost:8000/api/current")
    print("📊 Status endpoint: http://localhost:8000/api/status")
    if SEND_TO_LOKI:
        print("☁️  Grafana Loki: Enabled - Data will be sent to Grafana Cloud")
    else:
        print("☁️  Grafana Loki: Disabled")
    print()
    print("💡 Open http://localhost:8080 in your browser to view the web app")
    print("=" * 60)
    print()
    
    # Start FastAPI server
    uvicorn.run(app, host="0.0.0.0", port=8000)

