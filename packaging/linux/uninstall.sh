#!/usr/bin/env bash
# Remove o MiniClaude do Linux: ganchos do Claude Code, início automático, apps opcionais,
# atalho e o ambiente. A configuração (~/.config/MiniClaude) fica.
set -uo pipefail

DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
PREFIX="$DATA/MiniClaude"
VENV="$PREFIX/venv"

pkill -f "$VENV/bin/python -m miniclaude" 2>/dev/null
if [ -x "$VENV/bin/python" ]; then
    "$VENV/bin/python" -m miniclaude uninstall
fi
rm -rf "$PREFIX"
rm -f "$HOME/.local/bin/miniclaude" "$DATA/applications/miniclaude.desktop" \
      "$DATA/icons/hicolor/256x256/apps/miniclaude.png"
echo "MiniClaude removido. A configuração ficou em ${XDG_CONFIG_HOME:-$HOME/.config}/MiniClaude."
