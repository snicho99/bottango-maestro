"""A fake Bottango server for board-free testing of the driver.

Bottango is normally the server; this stands in for it. It performs the handshake,
registers one servo (identifier 0), and then repeatedly streams Bezier curves that
sweep the servo back and forth -- so you can watch the driver's interpolation loop
and rich display work without the Bottango app or a Maestro board.

Run this in one terminal:

    python tools/mock_bottango_server.py

and the driver in another (with mock_maestro = true, or a real board attached):

    python -m bottango_maestro --config config.toml
"""
from __future__ import annotations

import argparse
import asyncio
import time

HOST = "127.0.0.1"
PORT = 59225


async def _drain_replies(reader: asyncio.StreamReader) -> None:
    """Consume and discard the driver's OK / handshake replies."""
    try:
        while True:
            line = await reader.readuntil(b"\n")
            if not line:
                return
    except (asyncio.IncompleteReadError, ConnectionError):
        return


async def _handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    peer = writer.get_extra_info("peername")
    print(f"driver connected: {peer}")
    drain = asyncio.create_task(_drain_replies(reader))

    async def send(text: str) -> None:
        writer.write(text.encode())
        await writer.drain()

    start = time.monotonic()

    def now_ms() -> int:
        return int((time.monotonic() - start) * 1000)

    # Handshake, then register a servo spanning 1000-2000us.
    await send("hRQ,424242\n")
    await send("tSYN,0\n")
    await send("rSVPin,0,1000,2000,100000,1500\n")
    print("registered servo 0 (1000-2000us). Sweeping...")

    high = True
    try:
        while True:
            await send(f"tSYN,{now_ms()}\n")
            start_move = 0 if high else 8192
            end_move = 8192 if high else 0
            duration = 1000
            # Evenly-spaced collinear controls -> a smooth linear ramp.
            scx, ecx = duration // 3, -duration // 3
            scy = (end_move - start_move) // 3
            ecy = -(end_move - start_move) // 3
            await send(
                f"sC,0,0,{duration},{start_move},{scx},{scy},{end_move},{ecx},{ecy}\n"
            )
            high = not high
            await asyncio.sleep(duration / 1000.0)
    except (ConnectionError, OSError):
        pass
    finally:
        drain.cancel()
        print("driver disconnected")


async def main(host: str, port: int) -> None:
    server = await asyncio.start_server(_handle, host, port)
    print(f"mock Bottango server listening on {host}:{port} (Ctrl+C to quit)")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    try:
        asyncio.run(main(args.host, args.port))
    except KeyboardInterrupt:
        pass
