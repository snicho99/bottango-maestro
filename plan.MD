# Prompt: Bottango → Pololu Maestro Bridge (Python)

## Goal
Build a Python application that acts as a Bottango "networked driver" — implementing Bottango's WebSocket Driver API on one side — and translates the commands it receives into Pololu Maestro USB serial commands, driving servos connected to a Maestro board. Must run on both Windows and macOS - warn if anything you do is likely to block multi-platform use.

## Reference material
- Bottango Driver API spec (WebSocket protocol, command set, handshake/lifecycle): https://s3.us-west-1.amazonaws.com/bottango.com/GithubDocs/Readme_DriverAPI.pdf
- Bottango's own example Python networked driver, for protocol reference: https://github.com/EvanBottango/Bottango (BottangoNetworkedDriver folder)
- Pololu Maestro serial protocol (compact protocol command set): https://www.pololu.com/docs/0J40/5.e
- Existing Python Maestro serial class to use as a base for the Maestro-side code: https://github.com/FRC4564/Maestro

## Core requirements

### 1. Bottango WebSocket driver
- Implement a WebSocket server using the `websockets` library that speaks the Bottango Driver API: newline-terminated commands, comma-separated parameters, hash parameter can be ignored (network driver ignores hash per spec).
- Handle the full lifecycle: send `BOOT` on connect, respond to `hRQ` handshake request with `btngoHSK`, respond `OK` after each command, handle `STOP`.
- Support incoming commands needed for **servo effectors only** (ignore steppers, custom motors, audio, relay controllers, color events for v1):
  - `rSVPin` — register a servo (pin, min PWM, max PWM, max PWM change/sec, starting PWM)
  - `xUE` / `xE` — deregister one/all effectors
  - `xUC` / `xC` — clear curves on one/all effectors
  - `upE` — update signal bounds
  - `sycM` — sync/home an effector
  - `sC` — set motor curve (Bezier: start/end keyframe + duration)
  - `sCI` — set instant curve (immediate target)

### 2. Curve interpolation
- Bottango sends Bezier curves (start time, duration, start/end movement, control point tangents), not sampled positions. Implement a local interpolation loop that:
  - Samples each active curve at a fixed rate (start at 30–50Hz, make configurable)
  - Converts the compressed movement value (0–8192 per spec) into the servo's actual PWM target range (using the registered min/max from `rSVPin`)
  - Sends the resulting position to the Maestro side each tick
- Reference `src/BezierCurve.cpp` logic described in the Bottango driver API doc for how curves should be evaluated (the Arduino driver's source is the canonical implementation to imitate).

### 3. Maestro serial output
- Use `pyserial` to talk to the Maestro over its Command Port (USB Dual Port mode).
- Implement (or adapt from FRC4564/Maestro) the compact protocol `Set Target` command (`0x84`, channel, target low bits, target high bits) to actually move servos.
- Map registered Bottango effector identifiers to Maestro channel numbers (assume pin number registered via `rSVPin` = Maestro channel number, unless a config file says otherwise — see below).
- Auto-detect or accept a configurable serial port name (don't hardcode `COMx` or `/dev/tty...` — must work identically on Windows and macOS, where port names differ).

### 4. Config
- Simple config file (JSON or TOML) for: Maestro serial port (or "auto" to scan for it), WebSocket listen port, interpolation tick rate.

### 5. Visual feedback (v1 — build this now)
- Use `rich.live` to render a terminal table that updates in place, one row per registered servo channel, showing: channel/pin number, current target (raw PWM and/or 0–8192 compressed value), min/max bounds, last updated timestamp.
- Table refreshes at a reasonable rate (e.g. 10Hz) — don't spam a full redraw on every single serial write.
- This should run in the same process as the WebSocket server and interpolation loop; use asyncio throughout so the rich display, WebSocket handling, and serial writes don't block each other.

### 6. Explicitly out of scope for this pass
- Web page / browser-based visualization (planned as a round 2 addition later — structure the code so channel state is already centralized in one place, e.g. a shared dict/object, so a future web broadcaster can read from the same source without refactoring).
- Steppers, custom motors, audio events, color events, relay controllers.
- Packaging as a standalone distributable (PyInstaller etc.) — not needed yet, just needs to run via a normal Python environment on both OSes.

## Deliverables
- A runnable Python app (single entry point) with clear separation between: WebSocket/Bottango protocol handling, curve interpolation engine, Maestro serial output, and the rich.live display.
- A README covering: how to install dependencies, how to configure the serial port, how to point Bottango at this driver (WebSocket port/handshake expectations), and known platform differences between Windows and macOS (driver install on Windows, port naming, permissions).
- Test the handshake and at least one servo registration + curve playback end-to-end against a real or mocked Bottango connection before considering it done.