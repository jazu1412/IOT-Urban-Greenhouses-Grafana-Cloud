import json
import time
import os
import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import uvicorn

# Load environment variables from .env file
load_dotenv()

# ---------- CONFIG ----------
LOKI_BASE = os.getenv("LOKI_BASE", "https://logs-prod-021.grafana.net")
USERNAME = os.getenv("LOKI_USERNAME")
PASSWORD = os.getenv("LOKI_PASSWORD")
LOKI_QUERY_URL = f"{LOKI_BASE}/loki/api/v1/query"

LABEL_QUERY = '{service_name="arduino_dht"}'

# Validate required environment variables
if not USERNAME or not PASSWORD:
    print("⚠️  Warning: LOKI_USERNAME or LOKI_PASSWORD not set in .env file.")
    print("   Please create a .env file with your Grafana credentials.")
# ----------------------------

app = FastAPI()

# Allow local index.html to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_latest_from_loki():
    try:
        params = {
            "query": LABEL_QUERY,
            "limit": 1,
            "direction": "backward"
        }
        r = requests.get(
            LOKI_QUERY_URL,
            params=params,
            auth=(USERNAME, PASSWORD),
            timeout=5,
        )
        r.raise_for_status()
        data = r.json()

        # Loki returns streams -> values: [[ts, line], ...]
        results = data.get("data", {}).get("result", [])
        if not results:
            return None, "No data found"

        values = results[0].get("values", [])
        if not values:
            return None, "No values found in results"

        ts_ns, line = values[-1]  # latest
        reading = json.loads(line)

        ts_sec = int(int(ts_ns) / 1e9)
        iso_time = datetime.fromtimestamp(ts_sec).isoformat()

        return {
            "temp": reading.get("temp"),
            "humidity": reading.get("humidity"),
            "timestamp": iso_time,
        }, None
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            return None, f"Authentication failed: Invalid credentials for Loki API. Status: {e.response.status_code}"
        else:
            return None, f"HTTP error from Loki API: {e.response.status_code} - {e.response.text}"
    except requests.exceptions.RequestException as e:
        return None, f"Network error connecting to Loki API: {str(e)}"
    except json.JSONDecodeError as e:
        return None, f"Failed to parse response from Loki API: {str(e)}"
    except Exception as e:
        return None, f"Unexpected error: {str(e)}"

@app.get("/api/current")
def current_reading():
    latest, error = get_latest_from_loki()
    if error:
        return {"status": "error", "message": error}
    if latest is None:
        return {"status": "error", "message": "No data found"}
    return {"status": "ok", **latest}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
