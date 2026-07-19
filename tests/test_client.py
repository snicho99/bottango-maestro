"""In-process integration test for the asyncio Bottango client.

Spins up a fake Bottango *server* that runs the handshake and registers a servo,
then asserts the client handled it: correct handshake reply, OKs, and resulting
registry state. No hardware and no real Bottango required.
"""
import asyncio

import pytest

from bottango_maestro.bottango_client import run_client
from bottango_maestro.dispatch import Dispatcher
from bottango_maestro.maestro import MockMaestro


@pytest.mark.asyncio
async def test_handshake_and_register_end_to_end():
    dispatcher = Dispatcher(MockMaestro(), api_version="CUSTOM9")
    received: list[bytes] = []
    done = asyncio.Event()

    async def fake_bottango(reader, writer):
        # Bottango opens with a handshake request.
        writer.write(b"hRQ,999\n")
        await writer.drain()
        received.append(await reader.readuntil(b"\n"))  # btngoHSK,...
        received.append(await reader.readuntil(b"\n"))  # OK

        writer.write(b"tSYN,0\n")
        await writer.drain()
        await reader.readuntil(b"\n")  # OK

        writer.write(b"rSVPin,0,1000,2000,1000000,1500\n")
        await writer.drain()
        await reader.readuntil(b"\n")  # OK

        done.set()
        await asyncio.sleep(0.05)
        writer.close()

    server = await asyncio.start_server(fake_bottango, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    client_task = asyncio.create_task(run_client("127.0.0.1", port, dispatcher))

    async with server:
        await asyncio.wait_for(done.wait(), timeout=5)

    client_task.cancel()
    try:
        await client_task
    except asyncio.CancelledError:
        pass

    assert received[0].rstrip() == b"btngoHSK,CUSTOM9,999,1"
    assert received[1].rstrip() == b"OK"
    assert "0" in dispatcher.channels
    assert dispatcher.channels["0"].current_signal == 1500
