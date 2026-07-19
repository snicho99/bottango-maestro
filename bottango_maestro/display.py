"""Live terminal display of channel state using rich.

Renders one row per registered servo channel and refreshes in place at a modest
rate (so we don't redraw on every serial write). Reads straight from the
dispatcher's channel registry -- the single source of truth.
"""
from __future__ import annotations

import asyncio
import time

from rich.live import Live
from rich.table import Table

from .dispatch import Dispatcher
from .protocol import COMPRESSED_SIGNAL_MAX


def render(dispatcher: Dispatcher) -> Table:
    now = time.monotonic()
    table = Table(
        title=f"Bottango → Maestro  —  {dispatcher.connection_status}",
        caption=f"{len(dispatcher.channels)} channel(s)  ·  Ctrl+C to quit",
        expand=False,
    )
    table.add_column("Ch", justify="right")
    table.add_column("ID")
    table.add_column("Movement\n(0-8192)", justify="right")
    table.add_column("Signal\n(us)", justify="right")
    table.add_column("Target\n(qus)", justify="right")
    table.add_column("Min-Max\n(us)", justify="right")
    table.add_column("Updated", justify="right")

    for state in sorted(dispatcher.channels.values(), key=lambda s: s.channel):
        age = now - state.last_update if state.last_update else None
        updated = f"{age:.1f}s ago" if age is not None else "-"
        table.add_row(
            str(state.channel),
            state.identifier,
            f"{state.current_movement * COMPRESSED_SIGNAL_MAX:.0f}",
            f"{state.current_signal:.0f}",
            str(state.current_target_qus),
            f"{state.min_signal:.0f}-{state.max_signal:.0f}",
            updated,
        )
    return table


async def run_display(dispatcher: Dispatcher, display_rate: float, console=None) -> None:
    period = 1.0 / display_rate
    with Live(render(dispatcher), refresh_per_second=display_rate, console=console) as live:
        while True:
            live.update(render(dispatcher))
            await asyncio.sleep(period)
