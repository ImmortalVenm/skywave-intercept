#!/usr/bin/env python3
"""Start Skywave Intercept.

    python run.py              # http://127.0.0.1:5050 (this computer only)
    python run.py --lan        # allow phones/tablets/other PCs on your network
    python run.py --demo       # simulated data, no SDR needed
"""

import argparse
import atexit
import signal
import sys
import threading
import webbrowser

from skywave import APP_NAME, __version__, config
from skywave.app import app, stop_all


def main():
    s = config.load()
    ap = argparse.ArgumentParser(description=f"{APP_NAME} {__version__}")
    ap.add_argument("--host", default=s["host"], help="address to listen on (default %(default)s)")
    ap.add_argument("--port", type=int, default=s["port"], help="port (default %(default)s)")
    ap.add_argument("--lan", action="store_true", help="listen on all interfaces (0.0.0.0)")
    ap.add_argument("--demo", action="store_true", help="simulated data, no hardware needed")
    ap.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    args = ap.parse_args()

    host = "0.0.0.0" if args.lan else args.host
    app.config["DEMO"] = args.demo
    atexit.register(stop_all)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    url = f"http://127.0.0.1:{args.port}"
    print(f"{APP_NAME} {__version__}{' (DEMO MODE)' if args.demo else ''}")
    print(f"Open {url} in your browser. Press Ctrl+C to quit.")
    if host == "0.0.0.0":
        print("LAN access is ON - other devices can reach this page. There is no login; use on trusted networks only.")
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    app.run(host=host, port=args.port, threaded=True, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
