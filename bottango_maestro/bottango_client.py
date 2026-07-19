"""Asyncio TCP client that speaks the Bottango Driver API.

Bottango is the server; this driver connects out to it (default 127.0.0.1:59225)
over a raw, newline-framed TCP socket. The driver stays passive on connect -- it
does NOT announce itself with BOOT -- and waits for Bottango to open the
conversation with an ``hRQ`` handshake request. Every received command is parsed,
applied to shared state via the dispatcher, and acknowledged with the reply the
dispatcher returns.
"""
from __future__ import annotations

import asyncio

from . import protocol
from .dispatch import Dispatcher

_RECONNECT_DELAY_SECONDS = 2.0


async def run_client(host: str, port: int, dispatcher: Dispatcher) -> None:
    """Connect to Bottango and process commands, reconnecting forever."""
    while True:
        dispatcher.connection_status = f"connecting to {host}:{port}"
        try:
            reader, writer = await asyncio.open_connection(host, port)
        except OSError:
            dispatcher.connection_status = f"waiting for Bottango ({host}:{port})"
            await asyncio.sleep(_RECONNECT_DELAY_SECONDS)
            continue

        dispatcher.connection_status = f"connected to {host}:{port}"
        try:
            await _serve_connection(reader, writer, dispatcher)
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            dispatcher.connection_status = "disconnected"
        await asyncio.sleep(_RECONNECT_DELAY_SECONDS)


async def _serve_connection(reader, writer, dispatcher: Dispatcher) -> None:
    while True:
        raw = await reader.readuntil(b"\n")  # raises IncompleteReadError on close
        text = raw.decode(errors="replace").rstrip("\r\n")
        command = protocol.parse_line(text)
        reply = dispatcher.handle(command)
        if reply:
            writer.write(reply.encode())
            await writer.drain()
