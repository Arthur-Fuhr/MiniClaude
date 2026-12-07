#!/usr/bin/env bash
# Instalador do MiniClaude pro Linux, direto da última release do GitHub:
#   curl -fsSL https://arthur-fuhr.github.io/MiniClaude/install.sh | bash
set -euo pipefail
URL="https://github.com/Arthur-Fuhr/MiniClaude/releases/latest/download/MiniClaude-linux.tar.gz"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "Baixando o MiniClaude..."
curl -fsSL -o "$TMP/miniclaude.tar.gz" "$URL"
tar xzf "$TMP/miniclaude.tar.gz" -C "$TMP"
# </dev/tty: o instalador pode pedir a senha do sudo mesmo rodando por "curl | bash"
bash "$TMP/MiniClaude/packaging/linux/install.sh" </dev/tty
