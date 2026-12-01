"""Event bus: decoders publish events, browsers receive them over Server-Sent Events."""

import collections
import csv
import io
import json
import queue
import threading
import time
from datetime import datetime

from . import config

MAX_RECENT = 2000


class EventBus:
    def __init__(self):
        self._clients = set()
        self._lock = threading.Lock()
        self._recent = collections.defaultdict(lambda: collections.deque(maxlen=MAX_RECENT))

    def subscribe(self):
        q = queue.Queue(maxsize=5000)
        with self._lock:
            self._clients.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._clients.discard(q)

    def publish(self, mode, kind, data, keep=True):
        """kind: 'event' (decoded item), 'status', 'log', or 'snapshot'."""
        msg = {"mode": mode, "kind": kind, "ts": time.time(), "data": data}
        if kind == "event" and keep:
            self._recent[mode].append(msg)
            if config.get("log_to_disk"):
                self._write_disk(mode, msg)
        with self._lock:
            clients = list(self._clients)
        for q in clients:
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass  # slow browser: drop rather than block the decoder

    def recent(self, mode, limit=500):
        items = list(self._recent[mode])
        return items[-limit:]

    def clear(self, mode):
        self._recent[mode].clear()

    def export_csv(self, mode):
        rows = [m["data"] for m in self._recent[mode]]
        times = [m["ts"] for m in self._recent[mode]]
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["time"] + cols)
        for ts, r in zip(times, rows):
            w.writerow([datetime.fromtimestamp(ts).isoformat(timespec="seconds")] +
                       [r.get(c, "") for c in cols])
        return buf.getvalue()

    @staticmethod
    def _write_disk(mode, msg):
        try:
            config.LOG_DIR.mkdir(parents=True, exist_ok=True)
            name = config.LOG_DIR / f"{mode}-{datetime.now():%Y%m%d}.jsonl"
            with open(name, "a", encoding="utf-8") as f:
                f.write(json.dumps(msg) + "\n")
        except OSError:
            pass


bus = EventBus()
