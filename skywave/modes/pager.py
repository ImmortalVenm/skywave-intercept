"""POCSAG / FLEX pager decoding: rtl_fm | multimon-ng."""

import itertools
import random
import re

from .. import tools
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, fmt_m, gain_value, int_value, mhz

POCSAG_RE = re.compile(
    r"^(POCSAG\d+):\s*Address:\s*(\d+)\s+Function:\s*(\d+)(?:\s+(Alpha|Numeric|Skyper):\s?(.*))?$")
# multimon-ng >= 1.2: FLEX|2024-01-01 12:00:00|1600/2/K/A|08.112|001234567|ALN|text
FLEX_PIPE_RE = re.compile(r"^FLEX\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|(.*)$")
# older: FLEX: 2017-01-01 12:00:00 1600/2/K/A 08.112 [001234567] ALN text
FLEX_OLD_RE = re.compile(r"^FLEX:\s*(\S+ \S+)\s+(\S+)\s+(\S+)\s+\[(\d+)\]\s+(\S+)\s?(.*)$")

CLEAN_RE = re.compile(r"<(NUL|EOT|ETX|ETB|CR|LF|DLE|SOH|STX|ENQ|ACK|BEL|BS|HT|VT|FF|SO|SI|DC\d|NAK|SYN|CAN|EM|SUB|ESC|FS|GS|RS|US|DEL)>")


def clean(text):
    return CLEAN_RE.sub("", text or "").strip()


class PagerMode(Mode):
    name = "pager"
    title = "Pager"
    description = "Decode POCSAG 512/1200/2400 and FLEX pager messages."
    required_tools = ["rtl_fm", "multimon-ng"]
    fields = [
        {"name": "freq", "label": "Frequency (MHz)", "type": "text", "default": "152.0075"},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
        {"name": "squelch", "label": "Squelch (0 = off)", "type": "number", "default": 0},
        {"name": "protocols", "label": "Protocols", "type": "select", "default": "all",
         "options": ["all", "POCSAG", "FLEX"]},
    ]
    columns = [("protocol", "Protocol"), ("address", "Address"), ("function", "Func"),
               ("type", "Type"), ("message", "Message")]

    def build_commands(self, p):
        f = mhz(p.get("freq"), "152.0075")
        rtl = [tools.find("rtl_fm"), "-d", str(self.device), "-f", fmt_m(f), "-M", "fm",
               "-s", "22050", "-p", str(int_value(p.get("ppm"), 0, -200, 200, "PPM"))]
        g = gain_value(p.get("gain"))
        if g is not None:
            rtl += ["-g", str(g)]
        sq = int_value(p.get("squelch"), 0, 0, 1000, "Squelch")
        if sq:
            rtl += ["-l", str(sq)]
        rtl += ["-"]
        mm = [tools.find("multimon-ng"), "-t", "raw"]
        proto = p.get("protocols", "all")
        if proto in ("all", "POCSAG"):
            mm += ["-a", "POCSAG512", "-a", "POCSAG1200", "-a", "POCSAG2400"]
        if proto in ("all", "FLEX"):
            mm += ["-a", "FLEX"]
        mm += ["-f", "alpha", "-"]
        return [rtl, mm]

    def parse_line(self, line):
        line = line.strip()
        m = POCSAG_RE.match(line)
        if m:
            return {"protocol": m.group(1), "address": m.group(2), "function": m.group(3),
                    "type": m.group(4) or "Tone", "message": clean(m.group(5))}
        m = FLEX_PIPE_RE.match(line)
        if m:
            return {"protocol": "FLEX " + m.group(2).split("/")[0], "address": m.group(4).lstrip("0") or "0",
                    "function": m.group(3), "type": m.group(5), "message": clean(m.group(6))}
        m = FLEX_OLD_RE.match(line)
        if m:
            return {"protocol": "FLEX " + m.group(2).split("/")[0], "address": m.group(4).lstrip("0") or "0",
                    "function": m.group(3), "type": m.group(5), "message": clean(m.group(6))}
        return None

    def demo_lines(self):
        samples = [
            "POCSAG1200: Address: 1234567  Function: 3  Alpha:   UNIT 12 RESPOND TO 400 MAIN ST<NUL>",
            "POCSAG512: Address:  204812  Function: 0  Numeric: 805-555-0142",
            "POCSAG2400: Address:  993311  Function: 1",
            "FLEX|2026-11-26 19:02:11|1600/2/K/A|08.112|001992431|ALN|HVAC ALARM BLDG C ROOFTOP UNIT 3",
            "FLEX: 2026-11-26 19:03:40 3200/4/C/A 02.021 [000771100] ALN TEST PAGE - PLEASE IGNORE",
        ]
        for _ in itertools.count():
            yield random.choice(samples)
