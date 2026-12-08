import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import random
import threading
import time
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest
import serial

DIST_CM = Gauge("desk_distance_cm", "Distance to user in centimeters")
USER_PRESENT = Gauge("desk_user_present", "1 if user is sitting at desk, 0 otherwise")
AMBIENT_LIGHT = Gauge("desk_ambient_light", "Raw LDR light sensor reading (0-1023)")
TARGET_MINUTES = Gauge("desk_target_minutes", "Target focus duration set by potentiometer")
ROOM_TEMP_C = Gauge("desk_room_temp_c", "Room temperature in Celsius from LM35")
SESSION_ACTIVE = Gauge("desk_session_active", "1 if focus session is active, 0 otherwise")
FOCUS_MODE = Gauge("desk_focus_mode", "1 if focus mode is enabled, 0 otherwise")

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "index.html"

STALE_THRESHOLD_SEC = 3.0
_state_lock = threading.Lock()
_last_data_time: float | None = None
_serial_connected: bool = False
_mock_enabled: bool = False


def mark_data_received(from_serial: bool = False) -> None:
    global _last_data_time, _serial_connected
    with _state_lock:
        _last_data_time = time.monotonic()
        if from_serial:
            _serial_connected = True


def set_serial_connected(connected: bool) -> None:
    global _serial_connected
    with _state_lock:
        _serial_connected = connected


def get_connection_status() -> dict:
    with _state_lock:
        now = time.monotonic()
        if _last_data_time is None:
            age = None
            stale = True
        else:
            age = round(now - _last_data_time, 2)
            stale = age > STALE_THRESHOLD_SEC

        if _mock_enabled:
            connected = not stale
        else:
            connected = _serial_connected and not stale

        return {
            "connected": connected,
            "stale": stale,
            "mock": _mock_enabled,
            "seconds_since_update": age,
            "stale_threshold_sec": STALE_THRESHOLD_SEC,
        }


def update_metrics(payload: dict, from_serial: bool = False) -> None:
    if "dist" in payload:
        DIST_CM.set(payload["dist"])
    elif "dist_cm" in payload:
        DIST_CM.set(payload["dist_cm"])

    if "present" in payload:
        USER_PRESENT.set(payload["present"])
    if "light" in payload:
        AMBIENT_LIGHT.set(payload["light"])
    if "target_min" in payload:
        TARGET_MINUTES.set(payload["target_min"])
    if "temp_c" in payload:
        ROOM_TEMP_C.set(payload["temp_c"])
    if "session" in payload:
        SESSION_ACTIVE.set(payload["session"])
    if "focus" in payload:
        FOCUS_MODE.set(payload["focus"])

    mark_data_received(from_serial=from_serial)


def make_handler():
    class TelemetryHandler(BaseHTTPRequestHandler):
        def _set_cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._set_cors_headers()
            self.end_headers()

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]

            if path == "/status":
                body = json.dumps(get_connection_status()).encode("utf-8")
                self.send_response(200)
                self._set_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/metrics":
                payload = generate_latest()
                self.send_response(200)
                self._set_cors_headers()
                self.send_header("Content-Type", CONTENT_TYPE_LATEST)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path in ("/", "/index.html"):
                if INDEX_FILE.exists():
                    content = INDEX_FILE.read_bytes()
                    self.send_response(200)
                    self._set_cors_headers()
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                else:
                    msg = b"index.html not found next to exporter.py"
                    self.send_response(404)
                    self._set_cors_headers()
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)
                return

            msg = b"Not Found"
            self.send_response(404)
            self._set_cors_headers()
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)

        def log_message(self, format: str, *args) -> None:
            return

    return TelemetryHandler


def read_serial_loop(port: str, baudrate: int) -> None:
    while True:
        try:
            with serial.Serial(port, baudrate, timeout=2) as ser:
                time.sleep(2)
                set_serial_connected(True)
                print(f"Connected to {port} at {baudrate} baud.")
                while True:
                    raw_line = ser.readline().decode("utf-8", errors="ignore").strip()
                    if not raw_line.startswith("{"):
                        continue
                    try:
                        data = json.loads(raw_line)
                        update_metrics(data, from_serial=True)
                    except json.JSONDecodeError:
                        continue
        except serial.SerialException as exc:
            set_serial_connected(False)
            print(f"Serial error on {port}: {exc}. Retrying in 3s...")
            time.sleep(3)


def mock_loop() -> None:
    print("Mock mode active: generating simulated desk telemetry...")
    while True:
        dist = random.randint(42, 75)
        sample = {
            "dist": dist,
            "present": 1 if dist <= 85 else 0,
            "light": random.randint(350, 820),
            "target_min": random.choice([25, 45, 50, 60]),
            "temp_c": round(random.uniform(21.5, 25.0), 1),
            "session": 1,
            "focus": 1,
        }
        update_metrics(sample, from_serial=False)
        time.sleep(1)


def main() -> None:
    global _mock_enabled

    parser = argparse.ArgumentParser(description="Smart Desk Telemetry Prometheus Exporter")
    parser.add_argument("--port", default="COM5", help="Serial port (e.g. COM5 or /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=9600, help="Serial baudrate")
    parser.add_argument("--metrics-port", type=int, default=8000, help="HTTP port for dashboard & /metrics")
    parser.add_argument("--mock", action="store_true", help="Run with simulated sensor values")
    args = parser.parse_args()

    _mock_enabled = args.mock

    server = ThreadingHTTPServer(("0.0.0.0", args.metrics_port), make_handler())
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    print(f"Dashboard available at http://localhost:{args.metrics_port}/")
    print(f"Metrics available at http://localhost:{args.metrics_port}/metrics")

    worker = threading.Thread(
        target=mock_loop if args.mock else read_serial_loop,
        args=() if args.mock else (args.port, args.baud),
        daemon=True,
    )
    worker.start()

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        set_serial_connected(False)
        server.shutdown()
        server.server_close()
        print("\nExporter stopped cleanly.")


if __name__ == "__main__":
    main()