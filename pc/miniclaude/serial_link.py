"""Conexão USB serial com o ESP32, que se reconecta sozinha."""
from __future__ import annotations

import logging

import serial
import serial.tools.list_ports

log = logging.getLogger(__name__)

BAUD = 115200
KNOWN_VIDS = {0x10C4, 0x1A86}  # CP210x, CH340


def find_port(ports=None) -> str | None:
    if ports is None:
        ports = serial.tools.list_ports.comports()
    for p in ports:
        if getattr(p, "vid", None) in KNOWN_VIDS:
            return p.device
    return None


class SerialLink:
    def __init__(self, port_finder=find_port, opener=serial.Serial):
        self._find = port_finder
        self._open = opener
        self._ser = None
        self._buf = b""
        self._just_connected = False
        self._paused = False
        self.port: str | None = None

    def pause(self) -> None:
        """Solta a porta (o atualizador vai gravar o firmware) e não reconecta até resume()."""
        self._paused = True
        if self._ser is not None:
            self._drop()

    def resume(self) -> None:
        self._paused = False

    @property
    def connected(self) -> bool:
        return self._ser is not None

    def ensure_connected(self) -> bool:
        if self._ser is not None:
            return True
        if self._paused:
            return False
        port = self._find()
        if not port:
            return False
        try:
            self._ser = self._open(port, baudrate=BAUD, timeout=0)
        except (serial.SerialException, OSError) as e:
            log.debug("não abriu %s: %s", port, e)
            return False
        self._buf = b""
        self.port = port
        self._just_connected = True
        log.info("conectado em %s", port)
        return True

    def take_just_connected(self) -> bool:
        flag, self._just_connected = self._just_connected, False
        return flag

    def _drop(self) -> None:
        try:
            self._ser.close()
        except Exception:
            pass
        self._ser = None
        log.info("aparelho desconectado")

    def send(self, data: bytes) -> bool:
        if not self.ensure_connected():
            return False
        try:
            self._ser.write(data)
            return True
        except (serial.SerialException, OSError):
            self._drop()
            return False

    def read_lines(self) -> list[bytes]:
        if self._ser is None:
            return []
        try:
            n = self._ser.in_waiting
            if n:
                self._buf += self._ser.read(n)
        except (serial.SerialException, OSError):
            self._drop()
            return []
        *lines, self._buf = self._buf.split(b"\n")
        return [l.rstrip(b"\r") for l in lines if l.strip()]
