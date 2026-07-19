"""The interpolation tick loop: sample active curves and drive the Maestro."""
from __future__ import annotations

import asyncio

from .dispatch import Dispatcher


async def run_interpolation(dispatcher: Dispatcher, tick_rate: float) -> None:
    """Call ``dispatcher.update`` at a fixed rate until cancelled."""
    period = 1.0 / tick_rate
    while True:
        dispatcher.update()
        await asyncio.sleep(period)
