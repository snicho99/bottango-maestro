"""Bottango -> Pololu Maestro bridge.

Receives Bottango Driver-API commands over a raw TCP socket, samples the Bezier
motion curves locally, and drives servos on a Pololu Maestro over USB serial.
"""

__version__ = "0.1.0"
