"""ISM-band sensors (weather stations, tyre sensors, doorbells...) via rtl_433."""

import itertools
import json
import random
from datetime import datetime

from .. import tools
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, fmt_m, gain_value, int_value, mhz


class SensorsMode(Mode):
    name = "sensors"
    title = "Sensors"
    description = "Decode 433 / 315 / 868 / 915 MHz devices with rtl_433 (250+ protocols)."
    required_tools = ["rtl_433"]
    fields = [
        {"name": "freq", "label": "Frequency (MHz)", "type": "select", "default": "433.92",
         "options": ["433.92", "315", "345", "868.3", "915"]},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
    ]
    columns = [("model", "Model"), ("id", "ID"), ("channel", "Ch"), ("summary", "Readings"),
               ("battery", "Battery"), ("rssi", "RSSI")]

    def build_commands(self, p):
        f = mhz(p.get("freq"), "433.92")
        cmd = [tools.find("rtl_433"), "-d", str(self.device), "-f", fmt_m(f),
               "-p", str(int_value(p.get("ppm"), 0, -200, 200, "PPM")),
               "-F", "json", "-M", "time:iso", "-M", "level"]
        g = gain_value(p.get("gain"))
        if g is not None:
            cmd += ["-g", str(g)]
        return [cmd]

    SKIP = {"time", "model", "id", "channel", "battery_ok", "rssi", "snr", "noise", "mic",
            "mod", "freq", "freq1", "freq2", "protocol"}

    def parse_line(self, line):
        line = line.strip()
        if not line.startswith("{"):
            return None
        try:
            d = json.loads(line)
        except ValueError:
            return None
        readings = []
        for k, v in d.items():
            if k in self.SKIP:
                continue
            label = (k.replace("temperature_C", "temp °C").replace("temperature_F", "temp °F")
                     .replace("humidity", "hum %").replace("_", " "))
            readings.append(f"{label}: {v}")
        batt = d.get("battery_ok")
        return {
            "model": d.get("model", "?"), "id": str(d.get("id", "")),
            "channel": str(d.get("channel", "")), "summary": ", ".join(readings),
            "battery": "" if batt is None else ("OK" if batt else "LOW"),
            "rssi": d.get("rssi", ""), "raw": d,
        }

    def demo_lines(self):
        for _ in itertools.count():
            now = datetime.now().isoformat(timespec="seconds")
            yield random.choice([
                json.dumps({"time": now, "model": "Acurite-Tower", "id": 12345, "channel": "A",
                            "battery_ok": 1, "temperature_C": round(random.uniform(8, 22), 1),
                            "humidity": random.randint(40, 90), "rssi": -8.2}),
                json.dumps({"time": now, "model": "LaCrosse-TX141THBv2", "id": 77, "channel": 0,
                            "battery_ok": 0, "temperature_C": round(random.uniform(15, 25), 1),
                            "humidity": 55, "rssi": -14.0}),
                json.dumps({"time": now, "model": "Schrader-EG53MA4", "id": "A1B2C3",
                            "pressure_kPa": round(random.uniform(220, 240), 1),
                            "temperature_C": 21, "rssi": -19.4}),
            ])
