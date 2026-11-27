"""Listening post: tune a frequency and hear it in the browser (rtl_fm -> 16-bit PCM)."""

import math
import random
import struct
import time

from .. import tools
from ..process import Pipeline
from .base import DEVICE_FIELD, GAIN_FIELD, PPM_FIELD, Mode, fmt_m, gain_value, int_value, mhz

RATE = 24000


class ListenMode(Mode):
    name = "listen"
    title = "Listen"
    description = "Tune and listen live in your browser (NFM, WFM broadcast, AM airband, USB/LSB)."
    required_tools = ["rtl_fm"]
    fields = [
        {"name": "freq", "label": "Frequency (MHz)", "type": "text", "default": "162.550"},
        {"name": "mod", "label": "Mode", "type": "select", "default": "fm",
         "options": ["fm", "wbfm", "am", "usb", "lsb"]},
        {"name": "squelch", "label": "Squelch (0 = off)", "type": "number", "default": 0},
        DEVICE_FIELD, GAIN_FIELD, PPM_FIELD,
    ]
    columns = []

    def build_commands(self, p):
        f = mhz(p.get("freq"), "162.550")
        mod = p.get("mod", "fm")
        if mod not in ("fm", "wbfm", "am", "usb", "lsb"):
            raise ValueError("Unknown modulation")
        cmd = [tools.find("rtl_fm"), "-d", str(self.device), "-f", fmt_m(f), "-M", mod]
        # wbfm preset sets its own sample rates; -r afterwards forces 24 kHz output
        cmd += ["-r", str(RATE)] if mod == "wbfm" else ["-s", str(RATE)]
        cmd += ["-p", str(int_value(p.get("ppm"), 0, -200, 200, "PPM"))]
        g = gain_value(p.get("gain"))
        if g is not None:
            cmd += ["-g", str(g)]
        sq = int_value(p.get("squelch"), 0, 0, 1000, "Squelch")
        if sq:
            cmd += ["-l", str(sq)]
        cmd += ["-"]
        return [cmd]

    def _start_real(self, p):
        cmds = self.build_commands(p)
        self.log(" ".join(cmds[0]))
        self.pipeline = Pipeline(cmds, on_log=self.log, on_exit=self._on_exit, raw=True).start()

    def _run_demo(self):
        pass   # audio is generated in audio_chunks()

    def audio_chunks(self):
        """Yield raw s16le mono PCM at 24 kHz until stopped."""
        if self.demo:
            phase = 0.0
            while not self._stop_evt.is_set():
                samples = []
                for _ in range(2400):              # 0.1 s
                    phase += 2 * math.pi * 600 / RATE
                    v = 0.15 * math.sin(phase) + random.uniform(-0.05, 0.05)
                    samples.append(int(v * 32767))
                yield struct.pack(f"<{len(samples)}h", *samples)
                time.sleep(0.095)
            return
        out = self.pipeline.stdout if self.pipeline else None
        while out and not self._stop_evt.is_set():
            data = out.read(4800)
            if not data:
                break
            yield data
