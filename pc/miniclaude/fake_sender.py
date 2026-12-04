"""Manda dados de exemplo pro aparelho, pra testar as telas sem o Claude.

Uso: python -m miniclaude.fake_sender [--port COM7]
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime

import serial

from .protocol import alert_msg, now_msg, parse_device_line, time_msg, usage_msg
from .serial_link import BAUD, find_port


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    args = ap.parse_args(argv)
    port = args.port or find_port()
    if not port:
        print("Nenhum ESP32 encontrado (CP210x/CH340). Use --port COMx.")
        return 1
    ser = serial.Serial(port, BAUD, timeout=0.1)
    print(f"Conectado em {port}. Esperando o aparelho ligar...")

    def pump(seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            raw = ser.readline()
            msg = parse_device_line(raw) if raw else None
            if msg:
                print("  <- aparelho:", msg)

    pump(2.5)  # abrir a porta reinicia o ESP32
    local = datetime.now().astimezone()
    steps = [
        (usage_msg(78, 31, 1234567, 6120), 0, "tela de Uso: 78% / 31% / 1,2M / rst 1h42"),
        (time_msg(int(local.timestamp()), int(local.utcoffset().total_seconds())), 0, "relógio"),
        (now_msg("working"), 5, "Claude trabalhando: LED azul respirando"),
        (alert_msg("done", "MiniClaude", "fake0001"), 10, "alerta PRONTO (bip-bip agudo, LED verde)"),
        (alert_msg("waiting", "OutroProjeto", "fake0002"), 15, "alerta ESPERANDO (bip grave, LED laranja)"),
    ]
    for msg, wait, label in steps:
        ser.write(msg)
        print("->", label)
        pump(wait)
    print("Aperte o botão pra confirmar os alertas. Ctrl+C pra sair.")
    try:
        while True:
            ser.write(usage_msg(78, 31, 1234567, 6120))
            pump(5)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
