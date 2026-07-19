# bottango-maestro

A small Python app that acts as a Bottango **networked driver** and translates the
motion it receives into Pololu **Maestro** USB serial commands, driving servos on a
Maestro board.

Bottango sends Bézier motion curves over its Driver API; this app connects to Bottango,
samples those curves locally at a fixed tick rate, converts each sample into a Maestro
`Set Target` command, and shows live channel state in a terminal table. Runs on Windows
and macOS.

> **v1 scope:** servo effectors only. Steppers, custom motors, audio, color, and relay
> effectors are ignored (acknowledged but not acted on). A browser-based visualization is
> planned for a later round; channel state is already centralized to make that easy.

## How it connects

Bottango is the **server**; this driver is a **client** that connects out to it over a
raw, newline-framed TCP socket (Bottango calls this the *Socket Network Driver*). The
default address is `127.0.0.1:59225`. The driver stays quiet on connect and waits for
Bottango to start the handshake (`hRQ` → `btngoHSK`).

```
Bottango app  ──TCP 59225──▶  bottango-maestro  ──USB serial──▶  Maestro  ──▶  servos
 (curves)                     (samples + converts)               (Set Target)
```

## Install

Requires **Python 3.11+**. Use a virtual environment so the dependencies stay isolated
from your system Python.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt          # runtime: pyserial, rich
# or, for development (adds pytest):
pip install -r requirements-dev.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt          # runtime: pyserial, rich
# or, for development (adds pytest):
pip install -r requirements-dev.txt
```

The `.venv/` directory is gitignored. Activate it in each new shell (or call
`.venv/Scripts/python.exe` / `.venv/bin/python` directly) before running the app or tests.

## Configure

Copy the example config and edit it:

```powershell
# Windows (PowerShell)
Copy-Item config.toml.example config.toml
```

```bash
# macOS / Linux
cp config.toml.example config.toml
```

Key settings (see `config.toml.example` for the full list):

| Setting        | Default            | Notes |
|----------------|--------------------|-------|
| `bottango_host`/`bottango_port` | `127.0.0.1` / `59225` | Where the Bottango app is listening. |
| `api_version`  | `"CUSTOM9"`         | Echoed in the handshake. **Must match your Bottango build** or it will reject the driver. |
| `serial_port`  | `"auto"`            | `"auto"` scans for a Maestro; or set an explicit port (`"COM5"`, `/dev/cu.usbmodem...`). |
| `mock_maestro` | `false`             | Run with no board attached (state + display still work). |
| `tick_rate`    | `40`                | Curve sampling rate (Hz). |
| `display_rate` | `10`                | Terminal table refresh rate (Hz). |
| `[channel_map]`| —                   | Optional overrides: Bottango identifier → Maestro channel. By default the identifier is used directly as the channel. |

## Run

With the venv active (see Install):

```bash
python -m bottango_maestro --config config.toml
```

Then point Bottango at the driver: add a **Networked (Socket) Driver** in Bottango on the
same host/port, register a servo, and play an animation. The terminal table shows each
channel's movement, signal (µs), Maestro target (quarter-µs), bounds, and last-update age.

## Test it without hardware

A fake Bottango server is included so you can see everything work with no board and no
Bottango app. In one terminal:

```bash
python tools/mock_bottango_server.py
```

In another (with `mock_maestro = true` in your config, or a real board attached):

```bash
python -m bottango_maestro --config config.toml
```

The mock server does the handshake, registers one servo, and streams sweeping curves — you
should see the channel row animate back and forth.

Run the unit + integration tests with:

```bash
python -m pytest
```

## Maestro setup

1. Install the **Maestro Control Center** and set the board's serial mode to **USB Dual
   Port** (this exposes a *Command* port, which this app uses).
2. Optionally set each channel's min/max in the Control Center. Note the Maestro clamps to
   its own configured limits — if Bottango's `min`/`max` signal range is wider than the
   channel's Maestro limits, motion will be clipped by the board.
3. Servo min/max from Bottango are treated as pulse widths in **microseconds**; the Maestro
   `Set Target` value is in **quarter-microseconds** (the app multiplies by 4).

## Platform differences (Windows vs macOS)

| | Windows | macOS |
|---|---|---|
| **Driver install** | Install the Pololu Maestro drivers (bundled with Maestro Control Center) so the board enumerates. | No driver install needed. |
| **Port names** | Two `COMx` ports appear in Dual Port mode — a "Command Port" and a "TTL Port". Auto-detect picks the Command port by description; or set it explicitly, e.g. `"COM5"`. | Two `/dev/cu.usbmodem*` ports appear; auto-detect picks the lower-numbered (Command) one. Set explicitly if needed. |
| **Permissions** | Usually none. | Usually none for `/dev/cu.*`. If access is denied, check that no other app holds the port. |

Auto-detection matches Pololu's USB vendor id (`0x1FFB`). If you have more than one Pololu
device attached, set `serial_port` explicitly to avoid ambiguity.

## Project layout

```
bottango_maestro/
  __main__.py        entry point; wires up and runs the asyncio tasks
  config.py          TOML config loading
  state.py           ChannelState + registry + server clock (single source of truth)
  bottango_client.py asyncio TCP client: framing, handshake, dispatch
  protocol.py        parse command lines; build handshake/OK replies
  bezier.py          cubic Bézier evaluation (De Casteljau + bisection)
  dispatch.py        apply commands to state; interpolation tick that drives the Maestro
  conversion.py      movement → signal → quarter-µs, with slew limiting
  maestro.py         Maestro Set Target encoding + serial output + auto-detect
  display.py         rich.Live terminal table
tools/
  mock_bottango_server.py   fake Bottango server for board-free testing
tests/                pytest unit + integration tests
```

The protocol handling faithfully follows Bottango's open-source reference
`BottangoNetworkedDriver`, and the Bézier evaluation mirrors its `BezierCurve.py`.
