"""Utility meter reading (ERT SCM/IDM/R900, ~912 MHz) via rtl_tcp + rtlamr."""

import json
import random

from .. import tools
from ..process import Pipeline
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, gain_value, int_value


class MetersMode(Mode):
    name = "meters"
    title = "Meters"
    description = "Read broadcasts from compatible gas, water and electric meters with rtlamr."
    required_tools = ["rtl_tcp", "rtlamr"]
    fields = [
        {"name": "msgtype", "label": "Message types", "type": "text", "default": "scm,scm+,idm,r900"},
        {"name": "tcp_port", "label": "Local rtl_tcp port", "type": "number", "default": 1234},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
    ]
    columns = [("meter_id", "Meter ID"), ("type", "Msg"), ("ert_type", "ERT type"),
               ("consumption", "Consumption"), ("readings", "Reads")]
    key = "meter_id"

    def __init__(self):
        super().__init__()
        self.meters = {}
        self._tcp = None

    def _start_real(self, p):
        port = int_value(p.get("tcp_port"), 1234, 1024, 65535, "rtl_tcp port")
        tcp = [tools.find("rtl_tcp"), "-d", str(self.device), "-a", "127.0.0.1", "-p", str(port)]
        g = gain_value(p.get("gain"))
        if g is not None:
            tcp += ["-g", str(g)]
        ppm = int_value(p.get("ppm"), 0, -200, 200, "PPM")
        if ppm:
            tcp += ["-P", str(ppm)]
        self.log(" ".join(tcp))
        self._tcp = Pipeline([tcp], on_log=self.log, on_exit=self._on_exit).start()
        self._stop_evt.wait(2.0)    # let rtl_tcp open its port
        msg = "".join(ch for ch in str(p.get("msgtype") or "scm") if ch.isalnum() or ch in ",+")
        amr = [tools.find("rtlamr"), f"-server=127.0.0.1:{port}", "-format=json", f"-msgtype={msg}"]
        self.log(" ".join(amr))
        self.pipeline = Pipeline([amr], on_line=self.handle_line, on_log=self.log,
                                 on_exit=self._on_exit).start()

    def _cleanup(self):
        if self._tcp:
            self._tcp.stop()
            self._tcp = None

    def parse_line(self, line):
        line = line.strip()
        if not line.startswith("{"):
            return None
        try:
            d = json.loads(line)
        except ValueError:
            return None
        msg = d.get("Message") or {}
        mid = msg.get("ID") or msg.get("EndpointID") or msg.get("ERTSerialNumber")
        if mid is None:
            return None
        cons = msg.get("Consumption", msg.get("LastConsumptionCount", msg.get("LastConsumption", "")))
        kind = msg.get("Type", msg.get("EndpointType", msg.get("ERTType", "")))
        m = self.meters.setdefault(str(mid), {"meter_id": str(mid), "readings": 0})
        m.update(type=d.get("Type", ""), ert_type=kind, consumption=cons)
        m["readings"] += 1
        return dict(m)

    def demo_lines(self):
        meters = {"31234567": [12, 104233], "41112222": [7, 55012], "29876543": [3, 8801]}
        while True:
            mid = random.choice(list(meters))
            meters[mid][1] += random.randint(0, 3)
            yield json.dumps({"Time": "2026-11-26T19:00:00", "Type": "SCM",
                              "Message": {"ID": int(mid), "Type": meters[mid][0],
                                          "TamperPhy": 0, "TamperEnc": 0,
                                          "Consumption": meters[mid][1], "ChecksumVal": 1}})
