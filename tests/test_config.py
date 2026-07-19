"""Tests for TOML config loading."""
from bottango_maestro.config import load_config


def test_defaults_when_no_path():
    cfg = load_config(None)
    assert cfg.bottango_host == "127.0.0.1"
    assert cfg.bottango_port == 59225
    assert cfg.api_version == "CUSTOM9"
    assert cfg.serial_port == "auto"
    assert cfg.mock_maestro is False
    assert cfg.tick_rate == 40
    assert cfg.display_rate == 10
    assert cfg.channel_map == {}


def test_overrides_and_channel_map(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        """
bottango_host = "10.0.0.5"
bottango_port = 60000
serial_port = "COM7"
mock_maestro = true
tick_rate = 50
display_rate = 5

[channel_map]
"0" = 3
"1" = 4
"""
    )
    cfg = load_config(str(path))
    assert cfg.bottango_host == "10.0.0.5"
    assert cfg.bottango_port == 60000
    assert cfg.serial_port == "COM7"
    assert cfg.mock_maestro is True
    assert cfg.tick_rate == 50
    assert cfg.display_rate == 5
    assert cfg.channel_map == {"0": 3, "1": 4}
