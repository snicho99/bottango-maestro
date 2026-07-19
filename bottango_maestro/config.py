"""Configuration loading (TOML) with sensible defaults."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field


@dataclass
class Config:
    bottango_host: str = "127.0.0.1"
    bottango_port: int = 59225
    api_version: str = "CUSTOM9"
    serial_port: str = "auto"
    mock_maestro: bool = False
    tick_rate: float = 40.0
    display_rate: float = 10.0
    channel_map: dict[str, int] = field(default_factory=dict)


def load_config(path: str | None = None) -> Config:
    """Load config from a TOML file, or return defaults if no path is given."""
    data: dict = {}
    if path:
        with open(path, "rb") as f:
            data = tomllib.load(f)

    channel_map = {str(k): int(v) for k, v in data.get("channel_map", {}).items()}

    return Config(
        bottango_host=data.get("bottango_host", "127.0.0.1"),
        bottango_port=int(data.get("bottango_port", 59225)),
        api_version=data.get("api_version", "CUSTOM9"),
        serial_port=data.get("serial_port", "auto"),
        mock_maestro=bool(data.get("mock_maestro", False)),
        tick_rate=float(data.get("tick_rate", 40)),
        display_rate=float(data.get("display_rate", 10)),
        channel_map=channel_map,
    )
