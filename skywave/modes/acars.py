"""ACARS aircraft data-link messages via acarsdec (JSON output).

acarsdec forks use different options, so the command line comes from the
'acars_template' setting. Default matches TLeconte/acarsdec 3.x:
    acarsdec -o 4 [-g gain*10] -p ppm -r device freq1 freq2 ...
"""

import json
import random
import shlex
import time

from .. import config, tools
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, gain_value, int_value, mhz

US_FREQS = "131.550 130.025 129.125 131.125 130.450 131.725"


class AcarsMode(Mode):
    name = "acars"
    title = "ACARS"
    description = "Aircraft text messages on VHF (US default 131.550 MHz group). Up to 8 channels within ~2 MHz."
    required_tools = ["acarsdec"]
    fields = [
        {"name": "freqs", "label": "Frequencies (MHz, space separated)", "type": "text", "default": US_FREQS},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
    ]
    columns = [("flight", "Flight"), ("tail", "Tail"), ("label", "Label"), ("freq", "MHz"),
               ("text", "Message")]

    def build_commands(self, p):
        freqs = [f"{mhz(f, 131.55):.3f}" for f in str(p.get("freqs") or US_FREQS).split()]
        if not 1 <= len(freqs) <= 8:
            raise ValueError("Give 1 to 8 ACARS frequencies")
        g = gain_value(p.get("gain"))
        values = {
            "bin": "__BIN__",
            "gain_opt": "" if g is None else f"-g {int(g * 10)}",
            "gain": "" if g is None else str(g),
            "ppm": str(int_value(p.get("ppm"), 0, -200, 200, "PPM")),
            "device": str(self.device),
            "freqs": " ".join(freqs),
        }
        tmpl = config.get("acars_template")
        if "{gain}" in tmpl and g is None:
            tmpl = tmpl.replace("-g {gain}", "")
        parts = shlex.split(tmpl.format(**values))
        return [[tools.find("acarsdec") if x == "__BIN__" else x for x in parts]]

    def parse_line(self, line):
        line = line.strip()
        if not line.startswith("{"):
            return None
        try:
            d = json.loads(line)
        except ValueError:
            return None
        return {
            "flight": str(d.get("flight", "")).strip(),
            "tail": str(d.get("tail", "")).strip(".").strip(),
            "label": d.get("label", ""),
            "freq": d.get("freq", ""),
            "text": str(d.get("text", "")).replace("\r", " ").replace("\n", " ").strip(),
        }

    def demo_lines(self):
        msgs = [
            {"freq": 131.55, "tail": ".N8325S", "flight": "WN1462", "label": "H1", "text": "#DFB/PIREP SMOOTH FL350"},
            {"freq": 130.025, "tail": ".N76504", "flight": "UA0088", "label": "15", "text": "FST01KSFOKLAX3430N12011W"},
            {"freq": 131.55, "tail": ".N915NN", "flight": "AA2210", "label": "Q0", "text": ""},
        ]
        while True:
            m = dict(random.choice(msgs), timestamp=time.time())
            yield json.dumps(m)
