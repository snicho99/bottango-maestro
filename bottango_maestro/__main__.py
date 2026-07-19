"""Entry point: python -m bottango_maestro [--config config.toml]

Wires the Maestro output, command dispatcher, Bottango TCP client, interpolation
loop, and live display together and runs them concurrently on one asyncio loop.
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from .bottango_client import run_client
from .config import Config, load_config
from .dispatch import Dispatcher
from .display import run_display
from .interpolation import run_interpolation
from .maestro import Maestro, MockMaestro, find_command_port


def build_maestro(config: Config):
    if config.mock_maestro:
        return MockMaestro()

    port = config.serial_port
    if port == "auto":
        port = find_command_port()
        if not port:
            raise SystemExit(
                "No Pololu Maestro found. Plug one in (USB Dual Port mode), set "
                "`serial_port` in the config, or set `mock_maestro = true`."
            )
    return Maestro(port)


async def run(config: Config) -> None:
    maestro = build_maestro(config)
    dispatcher = Dispatcher(
        maestro,
        api_version=config.api_version,
        channel_map=config.channel_map,
    )
    tasks = [
        asyncio.create_task(run_client(config.bottango_host, config.bottango_port, dispatcher)),
        asyncio.create_task(run_interpolation(dispatcher, config.tick_rate)),
        asyncio.create_task(run_display(dispatcher, config.display_rate)),
    ]
    try:
        await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            task.cancel()
        maestro.close()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="bottango_maestro", description=__doc__)
    parser.add_argument("--config", help="Path to a TOML config file.")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    try:
        asyncio.run(run(config))
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)


if __name__ == "__main__":
    main()
