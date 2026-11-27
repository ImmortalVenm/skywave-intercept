"""Ship tracking (AIS, 161.975 / 162.025 MHz) via AIS-catcher JSON output."""

import json
import random

from .. import config, tools
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, gain_value, int_value


class AisMode(Mode):
    name = "ais"
    title = "Vessels"
    description = "Track ships and buoys (AIS) with AIS-catcher."
    required_tools = ["AIS-catcher"]
    fields = [DEVICE_FIELD, GAIN_FIELD, PPM_FIELD]
    columns = [("mmsi", "MMSI"), ("name", "Name"), ("callsign", "Callsign"), ("type", "Msg"),
               ("speed", "Speed kt"), ("course", "Course°"), ("destination", "Destination"),
               ("lat", "Lat"), ("lon", "Lon")]
    key = "mmsi"
    has_map = True

    def __init__(self):
        super().__init__()
        self.vessels = {}

    def build_commands(self, p):
        cmd = [tools.find("AIS-catcher"), f"-d:{self.device}", "-o", "5"]
        g = gain_value(p.get("gain"))
        cmd += ["-gr", "TUNER", "auto" if g is None else str(g)]
        ppm = int_value(p.get("ppm"), 0, -200, 200, "PPM")
        if ppm:
            cmd += ["-p", str(ppm)]
        return [cmd]

    def parse_line(self, line):
        line = line.strip()
        if not line.startswith("{"):
            return None
        try:
            d = json.loads(line)
        except ValueError:
            return None
        mmsi = d.get("mmsi")
        if not mmsi:
            return None
        v = self.vessels.setdefault(str(mmsi), {"mmsi": str(mmsi), "name": "", "callsign": "",
                                                 "type": "", "speed": None, "course": None,
                                                 "destination": "", "lat": None, "lon": None})
        v["type"] = d.get("type", v["type"])
        for src, dst in (("shipname", "name"), ("callsign", "callsign"), ("destination", "destination")):
            if d.get(src):
                v[dst] = str(d[src]).strip()
        for src in ("speed", "course"):
            if isinstance(d.get(src), (int, float)) and d[src] < 360:
                v[src] = d[src]
        lat, lon = d.get("lat"), d.get("lon")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and abs(lat) <= 90 and abs(lon) <= 180:
            v["lat"], v["lon"] = round(lat, 5), round(lon, 5)
        return dict(v)

    def demo_lines(self):
        lat0, lon0 = config.get("station_lat"), config.get("station_lon") - 0.4  # offshore
        ships = [(366999001, "PACIFIC TRADER", "WDA1234", "PORT HUENEME"),
                 (367123450, "SEA OTTER", "WDB9876", "MORRO BAY"),
                 (538004321, "EVER GLORY", "V7AB2", "LONG BEACH")]
        pos = {s[0]: [lat0 + random.uniform(-0.3, 0.3), lon0 + random.uniform(-0.3, 0.1)] for s in ships}
        while True:
            m, name, cs, dest = random.choice(ships)
            pos[m][0] += random.uniform(-0.01, 0.01)
            pos[m][1] += random.uniform(-0.01, 0.01)
            if random.random() < 0.3:
                yield json.dumps({"class": "AIS", "mmsi": m, "type": 5, "shipname": name,
                                  "callsign": cs, "destination": dest})
            else:
                yield json.dumps({"class": "AIS", "mmsi": m, "type": 1, "lat": pos[m][0],
                                  "lon": pos[m][1], "speed": round(random.uniform(0, 14), 1),
                                  "course": round(random.uniform(0, 359), 1)})
