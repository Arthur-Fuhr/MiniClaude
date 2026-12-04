"""Gera packaging/miniclaude.ico a partir do mesmo desenho do ícone da bandeja."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pc"))
from miniclaude.icon import make_icon  # noqa: E402

out = os.path.join(os.path.dirname(__file__), "miniclaude.ico")
make_icon(True).resize((256, 256)).save(out, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])
print("ícone:", out)
