"""Ícone da bandeja: quadrado arredondado laranja (conectado) ou cinza, com um "C"."""
from __future__ import annotations

from PIL import Image, ImageDraw

ORANGE = (0xD9, 0x77, 0x57)
GRAY = (0x88, 0x87, 0x80)


def make_icon(connected: bool) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, 61, 61), radius=14, fill=ORANGE if connected else GRAY)
    # "C" grosso desenhado como arco, pra não depender de fonte
    d.arc((16, 16, 47, 47), start=45, end=315, fill=(255, 255, 255), width=8)
    d.rectangle((28, 14, 34, 22), fill=(255, 255, 255))  # garante branco no topo do C
    return img
