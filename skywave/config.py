"""Settings storage. Everything lives in <app>/data so the install stays portable."""

import json
import os
import threading
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = APP_DIR / "data"
LOG_DIR = DATA_DIR / "logs"
BIN_DIR = APP_DIR / "bin"
CONFIG_FILE = DATA_DIR / "config.json"

DEFAULTS = {
    "host": "127.0.0.1",
    "port": 5050,
    "default_gain": "auto",       # "auto" or a dB number such as 40
    "default_ppm": 0,
    "log_to_disk": False,          # append decoded events to data/logs/*.jsonl
    "station_lat": 34.9530,        # map centre (Santa Maria, CA area by default)
    "station_lon": -120.4357,
    "tool_paths": {},              # optional overrides: {"rtl_fm": "C:/sdr/rtl_fm.exe"}
    "acars_template": "{bin} -o 4 {gain_opt} -p {ppm} -r {device} {freqs}",
}

_lock = threading.Lock()
_settings = None


def _ensure_dirs():
    for d in (DATA_DIR, LOG_DIR, BIN_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load():
    global _settings
    with _lock:
        _ensure_dirs()
        data = dict(DEFAULTS)
        if CONFIG_FILE.exists():
            try:
                data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass  # keep defaults if the file is damaged
        _settings = data
        return dict(_settings)


def get(key=None):
    if _settings is None:
        load()
    if key is None:
        return dict(_settings)
    return _settings.get(key, DEFAULTS.get(key))


def update(changes):
    """Merge changes (only known keys) and save to disk."""
    if _settings is None:
        load()
    with _lock:
        for k, v in changes.items():
            if k in DEFAULTS:
                _settings[k] = v
        _ensure_dirs()
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_settings, indent=2), encoding="utf-8")
        os.replace(tmp, CONFIG_FILE)
        return dict(_settings)
