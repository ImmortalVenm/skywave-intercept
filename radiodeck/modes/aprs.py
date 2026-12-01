"""APRS packet radio (144.390 MHz in North America): rtl_fm | multimon-ng -A -a AFSK1200."""

import random
import re

from .. import config, tools
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, fmt_m, gain_value, int_value, mhz

TNC2_RE = re.compile(r"^(?:APRS:\s*)?([A-Z0-9\-]{1,9})>([^:]+):(.*)$", re.I)
UNCOMP_RE = re.compile(r"^(\d{2})([\d ]{2}\.[\d ]{2})([NS])(.)(\d{3})([\d ]{2}\.[\d ]{2})([EW])(.)(.*)$")


def _b91(s):
    n = 0
    for ch in s:
        n = n * 91 + (ord(ch) - 33)
    return n


def parse_position(info):
    """Return (lat, lon, symbol, comment) or None. Handles plain, compressed and Mic-E."""
    if not info:
        return None
    t = info[0]
    if t in "!=/@":
        body = info[8:] if t in "/@" else info[1:]
        m = UNCOMP_RE.match(body)
        if m:
            lat = int(m.group(1)) + float(m.group(2).replace(" ", "0")) / 60
            lon = int(m.group(5)) + float(m.group(6).replace(" ", "0")) / 60
            if m.group(3) == "S":
                lat = -lat
            if m.group(7) == "W":
                lon = -lon
            return round(lat, 5), round(lon, 5), m.group(4) + m.group(8), m.group(9).strip()
        if len(body) >= 10 and not body[0].isdigit():       # compressed
            lat = 90 - _b91(body[1:5]) / 380926.0
            lon = -180 + _b91(body[5:9]) / 190463.0
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return round(lat, 5), round(lon, 5), body[0] + body[9], body[13:].strip()
    return None


def parse_mic_e(dest, info):
    if len(info) < 9 or info[0] not in "`'\x1c\x1d":
        return None
    d = dest.split("-")[0].upper()
    if len(d) < 6:
        return None
    digits = []
    for c in d[:6]:
        if c.isdigit():
            digits.append(int(c))
        elif "A" <= c <= "J":
            digits.append(ord(c) - ord("A"))
        elif "P" <= c <= "Y":
            digits.append(ord(c) - ord("P"))
        elif c in "KLZ":
            digits.append(0)
        else:
            return None
    lat = digits[0] * 10 + digits[1] + (digits[2] * 10 + digits[3] + (digits[4] * 10 + digits[5]) / 100) / 60
    north = "P" <= d[3] <= "Z"
    offset = "P" <= d[4] <= "Z"
    west = "P" <= d[5] <= "Z"
    lon_d = ord(info[1]) - 28 + (100 if offset else 0)
    if 180 <= lon_d <= 189:
        lon_d -= 80
    elif 190 <= lon_d <= 199:
        lon_d -= 190
    lon_m = ord(info[2]) - 28
    if lon_m >= 60:
        lon_m -= 60
    lon_h = ord(info[3]) - 28
    lon = lon_d + (lon_m + lon_h / 100) / 60
    if not north:
        lat = -lat
    if west:
        lon = -lon
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return round(lat, 5), round(lon, 5), info[8] + info[7], info[9:].strip()


class AprsMode(Mode):
    name = "aprs"
    title = "APRS"
    description = "Amateur packet radio positions and messages. 144.390 MHz in North America, 144.800 in Europe."
    required_tools = ["rtl_fm", "multimon-ng"]
    fields = [
        {"name": "freq", "label": "Frequency (MHz)", "type": "select", "default": "144.390",
         "options": ["144.390", "144.800", "145.825", "144.575"]},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
    ]
    columns = [("callsign", "Callsign"), ("dest", "To"), ("path", "Path"), ("lat", "Lat"),
               ("lon", "Lon"), ("comment", "Info / comment"), ("packets", "Pkts")]
    key = "callsign"
    has_map = True

    def __init__(self):
        super().__init__()
        self.stations = {}

    def build_commands(self, p):
        f = mhz(p.get("freq"), "144.390")
        rtl = [tools.find("rtl_fm"), "-d", str(self.device), "-f", fmt_m(f), "-M", "fm",
               "-s", "22050", "-p", str(int_value(p.get("ppm"), 0, -200, 200, "PPM"))]
        g = gain_value(p.get("gain"))
        if g is not None:
            rtl += ["-g", str(g)]
        rtl += ["-"]
        mm = [tools.find("multimon-ng"), "-t", "raw", "-A", "-a", "AFSK1200", "-"]
        return [rtl, mm]

    def parse_line(self, line):
        line = line.strip()
        if not line.startswith("APRS:"):
            return None
        m = TNC2_RE.match(line)
        if not m:
            return None
        src, rest, info = m.group(1).upper(), m.group(2), m.group(3)
        dest, _, path = rest.partition(",")
        s = self.stations.setdefault(src, {"callsign": src, "dest": "", "path": "", "lat": None,
                                          "lon": None, "symbol": "", "comment": "", "packets": 0})
        s["packets"] += 1
        s["dest"], s["path"] = dest, path
        pos = parse_position(info) or parse_mic_e(dest, info)
        if pos:
            s["lat"], s["lon"], s["symbol"], s["comment"] = pos
        else:
            s["comment"] = info.strip()
        return dict(s)

    def demo_lines(self):
        lat0, lon0 = config.get("station_lat"), config.get("station_lon")

        def ddmm(v, lat):
            a = abs(v)
            deg = int(a)
            mins = (a - deg) * 60
            hemi = ("N" if v >= 0 else "S") if lat else ("E" if v >= 0 else "W")
            return f"{deg:02d}{mins:05.2f}{hemi}" if lat else f"{deg:03d}{mins:05.2f}{hemi}"

        calls = ["K6SMA-9", "W6YX", "KJ6ABC-7", "N6VV-10", "SANLUIS"]
        while True:
            c = random.choice(calls)
            la, lo = lat0 + random.uniform(-0.4, 0.4), lon0 + random.uniform(-0.4, 0.4)
            if random.random() < 0.15:
                yield f"APRS: {c}>APRS,WIDE2-1::BLN1     :Net tonight 7pm on 146.94"
            else:
                yield f"APRS: {c}>APDW16,WIDE1-1,WIDE2-1:!{ddmm(la, True)}/{ddmm(lo, False)}>Demo station"
