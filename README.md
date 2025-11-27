# Smart Micro-Climate Monitor for Urban Greenhouses

A real-time temperature and humidity monitoring system using Arduino DHT22 sensor with a beautiful web interface.

## Hardware Setup

- Arduino Uno
- DHT22 temperature & humidity sensor
- I²C 16×2 LCD display
- USB cable to connect Arduino to computer

## Software Setup

### 1. Install Dependencies

```bash
# Create virtual environment (if not already created)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install required packages
pip install fastapi uvicorn pyserial python-dotenv
```

### 2. Configure Environment Variables

Create a `.env` file in the project root with your Grafana credentials:

```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your credentials
nano .env  # or use your preferred editor
```

The `.env` file should contain:
```env
LOKI_BASE=https://logs-prod-021.grafana.net
LOKI_URL=https://logs-prod-021.grafana.net/loki/api/v1/push
LOKI_USERNAME=your_grafana_username
LOKI_PASSWORD=your_grafana_password_token
SEND_TO_LOKI=True
```

**Important:** The `.env` file is already in `.gitignore` and will not be committed to version control.

### 3. Upload Arduino Code

Upload the provided Arduino code to your Arduino Uno using the Arduino IDE.

### 4. Find Arduino Port (Optional)

```bash
python find_arduino_port.py
```

This will show you the Arduino's serial port. You can manually set it in `arduino_api.py` if auto-detection doesn't work.

### 5. Start the API Server

```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate
python arduino_api.py
```

The server will:
- Auto-detect your Arduino port
- Read temperature and humidity data
- Serve it via API at `http://localhost:8000/api/current`

### 6. Start the Web Server

In a new terminal:

```bash
cd /path/to/collect
python3 -m http.server 8080
```

### 7. Open the Web App

Open your browser and go to: **http://localhost:8080**

## Features

- ✅ Real-time temperature and humidity readings
- ✅ Visual status indicators (Optimal/Warning/Critical)
- ✅ Smart alerts with actionable recommendations
- ✅ Automatic threshold detection
- ✅ Siren alert with rolling red light when conditions are out of range
- ✅ Automatic data logging to Grafana Cloud Loki
- ✅ Beautiful, responsive UI

## API Endpoints

- `GET /api/current` - Get latest temperature and humidity reading
- `GET /api/status` - Get connection status

## Troubleshooting

### Arduino not detected
- Make sure Arduino is connected via USB
- Check if the port is correct in `arduino_api.py`
- Try running `python find_arduino_port.py` to find available ports

### No data showing
- Verify Arduino code is uploaded and running
- Check serial monitor in Arduino IDE to see if data is being sent
- Ensure baud rate matches (9600)

### API connection error
- Make sure `arduino_api.py` is running on port 8000
- Check browser console for errors
- Verify CORS is enabled (it should be by default)

### Grafana logging not working
- Verify `.env` file exists and contains correct credentials
- Check that `LOKI_USERNAME` and `LOKI_PASSWORD` are set correctly
- Ensure `SEND_TO_LOKI=True` in `.env` file
- Check server console for Grafana push errors

## Project Structure

```
collect/
├── arduino_api.py          # API server that reads from Arduino
├── collect-reading.py      # Alternative: reads from Grafana Loki
├── find_arduino_port.py    # Helper to find Arduino port
├── index.html              # Web app interface
├── .env                    # Environment variables (not in git)
├── .env.example            # Example environment file
└── README.md               # This file
```

## Security Notes

- **Never commit `.env` file to version control** - it contains sensitive credentials
- The `.env` file is already in `.gitignore`
- Use `.env.example` as a template for other developers
- Keep your Grafana credentials secure and rotate them periodically

