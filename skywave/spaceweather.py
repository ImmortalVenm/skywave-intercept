"""HF propagation / space weather from NOAA SWPC public JSON feeds (no SDR needed)."""

import json
import ssl
import time
import urllib.request

KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json"
SCALES_URL = "https://services.swpc.noaa.gov/products/noaa-scales.json"
FLUX_URL = "https://services.swpc.noaa.gov/json/f107_cm_flux.json"

_cache = {"time": 0, "data": None}


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SkywaveIntercept/1.0"})
    with urllib.request.urlopen(req, timeout=10, context=ssl.create_default_context()) as r:
        return json.loads(r.read().decode("utf-8"))


def _parse_kp(raw):
    rows = []
    if raw and isinstance(raw[0], list):            # older format: header row + lists
        header = raw[0]
        raw = [dict(zip(header, r)) for r in raw[1:]]
    for r in raw or []:
        try:
            rows.append({"time": r.get("time_tag"), "kp": float(r.get("Kp"))})
        except (TypeError, ValueError):
            continue
    return rows[-24:]


def _parse_flux(raw):
    if isinstance(raw, list) and raw:
        last = raw[0] if "time_tag" in raw[0] and raw[0]["time_tag"] > raw[-1].get("time_tag", "") else raw[-1]
        for k in ("flux", "observed_flux", "adjusted_flux"):
            if k in last:
                return {"time": last.get("time_tag"), "flux": last[k]}
    return None


def summary(force=False):
    if not force and _cache["data"] and time.time() - _cache["time"] < 300:
        return _cache["data"]
    data = {"fetched": time.time(), "errors": []}
    try:
        data["kp"] = _parse_kp(_get(KP_URL))
    except Exception as e:
        data["kp"] = []
        data["errors"].append(f"Kp: {e}")
    try:
        s = _get(SCALES_URL).get("0", {})
        data["scales"] = {k: {"scale": s.get(k, {}).get("Scale"), "text": s.get(k, {}).get("Text")}
                          for k in ("R", "S", "G")}
    except Exception as e:
        data["scales"] = {}
        data["errors"].append(f"Scales: {e}")
    try:
        data["flux"] = _parse_flux(_get(FLUX_URL))
    except Exception as e:
        data["flux"] = None
        data["errors"].append(f"F10.7: {e}")
    _cache.update(time=time.time(), data=data)
    return data
