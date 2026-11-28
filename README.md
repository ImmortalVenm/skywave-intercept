# Skywave Intercept

Browser-based SDR signal monitoring for **Windows 10/11** and **Ubuntu / Raspberry Pi OS**.
Plug in an RTL-SDR, open the web page, and decode pagers, weather sensors, aircraft, ships,
APRS, ACARS and utility meters, or just listen to a frequency. Everything runs in one dashboard.

Inspired by [iNTERCEPT](https://github.com/smittix/intercept) (Apache-2.0). This is an
independent, original implementation; no iNTERCEPT code is used.

![Pager decoding (demo mode)](docs/screenshots/pager.png)

## How it works

Skywave Intercept is a small Python web server. When you press **Start** on a mode, it runs a
proven open-source decoder (rtl_fm, multimon-ng, rtl_433, dump1090, AIS-catcher, acarsdec or
rtlamr) against your RTL-SDR. It reads the decoder's output line by line, turns each decode
into a clean record, and streams it to your browser in real time. You get one consistent
interface instead of a separate command-line window for each decoder.

- **No cloud, no account.** Everything runs on your own PC, and nothing is uploaded anywhere.
- **Same app on Windows and Linux.** One codebase, with an installer for each.
- **Works from any device.** Use `--lan` and open it on a phone, tablet or another PC.

## Requirements

| | Minimum |
|---|---|
| OS | Windows 10/11 (64-bit), or Ubuntu / Debian / Raspberry Pi OS (64-bit) |
| Python | 3.9 or newer (the Windows installer can install it for you) |
| Radio | An RTL-SDR dongle (RTL2832U), e.g. RTL-SDR Blog V3/V4 or a Nooelec NESDR |
| Antenna | Matched to the band: ~1090 MHz for aircraft, ~162 MHz for AIS/weather, ~144 MHz for APRS, 433 MHz for sensors |
| Browser | Any current Chrome, Edge or Firefox |

## Features (v1.0.0)

| Mode | What it does | Decoder it runs |
|---|---|---|
| Pager | POCSAG 512/1200/2400 + FLEX messages | `rtl_fm` → `multimon-ng` |
| Sensors | 433/315/868/915 MHz weather stations, tyre sensors, doorbells (250+ protocols) | `rtl_433` |
| Aircraft | ADS-B live map + table. **Local** (runs dump1090) or **Remote** (reads port 30003 from another PC) | `dump1090` / `readsb` |
| Vessels | AIS ship map + table | `AIS-catcher` |
| ACARS | Aircraft VHF text messages, up to 8 channels | `acarsdec` |
| APRS | Ham packet positions on a map (plain, compressed and Mic-E) | `rtl_fm` → `multimon-ng` |
| Meters | ERT SCM/SCM+/IDM/R900 utility meter broadcasts | `rtl_tcp` → `rtlamr` |
| Listen | Tune and hear audio in the browser: NFM, WFM, AM, USB, LSB | `rtl_fm` |
| Space weather | Kp index, NOAA R/S/G scales, 10.7 cm flux for HF propagation | NOAA SWPC (internet) |

Also included:
- Device detection, plus a lock so two modes can't fight over one dongle
- CSV export per mode, plus optional logging of every decode to `data/logs/*.jsonl`
- Tools page that shows which decoders are installed and how to get the missing ones
- `--demo` mode with simulated data, for trying the UI without an SDR
- `--lan` to open it from a phone, iPad or another PC on your network

## Screenshots

| Dashboard | Tools & settings |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Tools](docs/screenshots/tools.png) |

*Screenshots taken in `--demo` mode with simulated data.*

## Install: Windows

1. Install the **WinUSB driver** for your dongle with [Zadig](https://zadig.akeo.ie) if you haven't already.
   (If SDR#, SDR++ or SDR Console already work with the dongle, this is done.)
2. Download or clone this repo, e.g. to `C:\SDR\skywave-intercept`.
3. Double-click **`install\install_windows.bat`**.
   - It installs Python 3.12 via winget if needed, creates `.venv`, and installs Flask.
   - It downloads the latest Windows builds of rtl-sdr (RTL-SDR Blog), rtl_433, AIS-catcher,
     rtlamr and multimon-ng from their GitHub releases into `bin\`, when a Windows zip exists.
   - It creates a **Skywave Intercept** desktop shortcut.
4. Double-click the shortcut. Your browser opens at `http://127.0.0.1:5050`.

> Some projects don't publish Windows builds (notably **acarsdec**, and sometimes **multimon-ng**
> and **dump1090**). The installer warns you about these. You can copy any `.exe` into `bin\`
> and it will be found automatically. For aircraft on Windows, the easiest route is the
> **Remote** source pointed at a Linux box that runs dump1090.

## Install: Ubuntu / Debian / Raspberry Pi OS

```bash
git clone https://github.com/ImmortalVenm/skywave-intercept.git
cd skywave-intercept
./install/install_linux.sh            # core: pager, sensors, APRS, listen, ADS-B
./install/install_linux.sh --all      # also builds AIS-catcher, acarsdec, installs rtlamr
./start.sh
```

Installer options: `--with-ais`, `--with-acars`, `--with-meters`, `--rtlsdr-blog` (builds the
RTL-SDR Blog driver; **required for the Blog V4**, optional for V3), `--service` (runs at boot
with LAN access), `--no-blacklist`.

The installer blacklists the `dvb_usb_rtl28xxu` TV driver. **Unplug and re-plug the dongle,
or reboot, afterwards.**

## Running

```
start.bat / ./start.sh            this computer only (http://127.0.0.1:5050)
start.bat --lan                   allow other devices on your network
start.bat --demo                  simulated data, no SDR needed
start.bat --port 5051             different port
```

There is **no login**. Only use `--lan` on a network you trust.

## Tips

- **One dongle = one mode at a time.** Stop one mode before starting another on the same SDR.
  With two dongles, pick a different "SDR device #" for each mode.
- **Gain:** start with `auto`, then try fixed values (e.g. 30–45 dB) if decoding is weak.
- **PPM:** the RTL-SDR Blog V3 has a 1 PPM TCXO, so 0 is usually right. Cheap dongles may need
  a correction. Set the default under *Tools & settings*.
- **Aircraft from another PC:** set Source = `remote`, Host = that PC's IP, Port = `30003`.
  The other PC must run dump1090 with `--net`.
- **Map centre:** set your station latitude/longitude under *Tools & settings*.
- **ACARS:** acarsdec forks use different command-line options. If yours isn't the
  TLeconte 3.x version, edit the *ACARS command template* setting. Placeholders:
  `{bin} {gain_opt} {gain} {ppm} {device} {freqs}`.
- **Listen:** the browser plays the audio. Click the page once first if your browser
  blocks autoplay.

## Troubleshooting

| Problem | Fix |
|---|---|
| "No RTL-SDR found" | Windows: run Zadig (WinUSB). Linux: re-plug after install, check `rtl_test`. |
| `usb_claim_interface error -6` | Another program (SDR#, SDR++, dump1090, or another mode) is using the dongle. |
| Mode stops right away | Open **Decoder log** under the table to see the decoder's own error message. |
| Tool shows ❌ on the Tools page | Follow the hint shown, or copy the program into `bin/`, or set a full path in `data/config.json` → `tool_paths`. |
| Map tiles missing | Map tiles come from OpenStreetMap, so that part needs internet. |

## Project layout

```
run.py                  start the web server
skywave/app.py          Flask routes + live event stream (Server-Sent Events)
skywave/modes/*.py      one file per decoder mode (command builder + output parser + demo data)
skywave/process.py      runs decoder programs and pipes them together (Windows + Linux)
skywave/devices.py      dongle detection and per-device lock
skywave/tools.py        finds decoder programs (bin/, PATH, ~/go/bin, config overrides)
skywave/static, templates   web UI (plain JS, Leaflet bundled locally)
install/                Windows and Linux installers
tests/                  parser tests:  python tests/test_parsers.py
```

To add a mode, copy `skywave/modes/sensors.py`, change `build_commands`, `parse_line`,
`fields` and `columns`, then register it in `skywave/modes/__init__.py`. The UI builds itself
from those definitions.

## Legal

Receiving radio signals is legal in most places, but some laws restrict **using or sharing the
contents** of what you hear. In the US, for example, the ECPA covers pager and cellular
traffic. Check your local laws. Don't transmit, and don't act on intercepted private
messages.

## Credits & licences

Skywave Intercept is MIT licensed (see `LICENSE`). It runs, but does not include, these
separately licensed programs: rtl-sdr, multimon-ng, rtl_433, dump1090/readsb, AIS-catcher,
acarsdec and rtlamr. Leaflet (BSD-2-Clause) is bundled in `skywave/static/vendor/leaflet`.
Space weather data comes from NOAA SWPC.
