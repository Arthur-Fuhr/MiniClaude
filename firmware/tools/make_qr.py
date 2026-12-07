"""Gera src/install_qr.h: o QR code do link de instalação, pronto pra desenhar.
Rode de novo só se o link mudar:  python tools/make_qr.py  (precisa: pip install segno)"""
from pathlib import Path

import segno

URL = "https://arthur-fuhr.github.io/MiniClaude"
qr = segno.make(URL, error="l", micro=False)
rows = [[bool(v) for v in row] for row in qr.matrix]
n = len(rows)
bytes_per_row = (n + 7) // 8
data = []
for row in rows:
    for b in range(bytes_per_row):
        v = 0
        for bit in range(8):
            x = b * 8 + bit
            if x < n and row[x]:
                v |= 1 << (7 - bit)
        data.append(v)
out = Path(__file__).resolve().parents[1] / "src" / "install_qr.h"
lines = ", ".join(f"0x{v:02x}" for v in data)
out.write_text(f"""#pragma once
#include <cstdint>

// Gerado por tools/make_qr.py: QR code de "{URL}" (versão {qr.version}, {n}x{n}).
// Cada linha tem {bytes_per_row} bytes; bit 7 = módulo mais à esquerda; 1 = módulo escuro.
static const char* const INSTALL_URL = "{URL}";
static const uint8_t INSTALL_QR_SIZE = {n};
static const uint8_t INSTALL_QR_ROW_BYTES = {bytes_per_row};
static const uint8_t INSTALL_QR[] = {{{lines}}};
""")
print(out, qr.version, n)
