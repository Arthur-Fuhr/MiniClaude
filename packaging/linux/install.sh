#!/usr/bin/env bash
# Instala o programa do PC do MiniClaude no Linux, só pro usuário atual (sem sudo, exceto
# pra instalar pacotes do sistema que faltarem e pra liberar a porta USB serial).
#
#   bash packaging/linux/install.sh          instala / atualiza
#   bash packaging/linux/uninstall.sh        remove
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
PREFIX="$DATA/MiniClaude"
VENV="$PREFIX/venv"
BIN="$HOME/.local/bin"

say() { printf '\033[1;33m==>\033[0m %s\n' "$*"; }

# ---------- pacotes do sistema ----------
# python3-tk: janelas (Conectar, Apps). python3-gi + AppIndicator: ícone perto do relógio.
missing=()
python3 -c 'import venv, ensurepip' 2>/dev/null || missing+=(python3-venv)
python3 -c 'import tkinter' 2>/dev/null || missing+=(python3-tk)
python3 -c 'import gi' 2>/dev/null || missing+=(python3-gi)
python3 - 2>/dev/null <<'PY' || missing+=(gir1.2-ayatanaappindicator3-0.1)
import gi
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
except ValueError:
    gi.require_version("AppIndicator3", "0.1")
PY
if ((${#missing[@]})); then
    if [ -n "${MINICLAUDE_UPDATE:-}" ]; then
        # atualização automática: sem terminal pra pedir a senha do sudo
        echo "Aviso: faltam pacotes do sistema (${missing[*]}); rode o instalador à mão."
    elif command -v apt-get >/dev/null; then
        say "Instalando pacotes do sistema: ${missing[*]} (pede a senha do sudo)"
        sudo apt-get install -y "${missing[@]}"
    else
        echo "Faltam pacotes do sistema: ${missing[*]}"
        echo "Instale pelo gerenciador de pacotes da sua distro e rode de novo."
        exit 1
    fi
fi

# ---------- programa ----------
# atualizando: fecha o que está aberto (senão a versão velha continua rodando)
pkill -f "$VENV/bin/python -m miniclaude" 2>/dev/null && sleep 1 || true
say "Criando o ambiente em $VENV"
# --system-site-packages: o ícone da bandeja usa o python3-gi do sistema
python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q "$REPO/pc"

mkdir -p "$BIN"
cat > "$BIN/miniclaude" <<SH
#!/bin/sh
exec "$VENV/bin/python" -m miniclaude "\$@"
SH
chmod +x "$BIN/miniclaude"

# ---------- ícone e atalho no menu ----------
ICON_DIR="$DATA/icons/hicolor/256x256/apps"
mkdir -p "$ICON_DIR" "$DATA/applications"
"$VENV/bin/python" -c "from miniclaude.icon import make_icon; make_icon(True).resize((256, 256)).save('$ICON_DIR/miniclaude.png')"
cat > "$DATA/applications/miniclaude.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=MiniClaude
Comment=Mostra o uso do Claude Code no MiniClaude
Exec="$VENV/bin/python" -m miniclaude tray
Icon=miniclaude
Terminal=false
Categories=Utility;
DESK
command -v update-desktop-database >/dev/null && update-desktop-database -q "$DATA/applications" || true

# ---------- ganchos do Claude Code + iniciar com o sistema ----------
say "Ligando os ganchos do Claude Code e o início automático"
"$VENV/bin/python" -m miniclaude install

# ---------- porta USB serial ----------
# No Linux a porta do ESP32 (/dev/ttyUSB0, /dev/ttyACM0) é do grupo dialout (uucp no Arch).
group=dialout
getent group uucp >/dev/null && ! getent group dialout >/dev/null && group=uucp
relogin=0
if [ -z "${MINICLAUDE_UPDATE:-}" ] && ! id -nG "$USER" | tr ' ' '\n' | grep -qx "$group"; then
    say "Liberando a porta USB: adicionando $USER ao grupo $group (pede a senha do sudo)"
    sudo usermod -aG "$group" "$USER"
    relogin=1
fi
# o brltty (leitor braille) do Ubuntu "rouba" o CH340 do ESP32; avisa se estiver instalado
if command -v brltty >/dev/null; then
    echo "Aviso: o brltty está instalado e costuma pegar a porta do CH340."
    echo "       Se o aparelho não conectar: sudo apt remove brltty"
fi

say "Pronto!"
if ((relogin)); then
    echo "Saia da sessão e entre de novo (ou reinicie) pra porta USB funcionar."
    echo "Depois o MiniClaude abre sozinho; ou abra 'MiniClaude' no menu de aplicativos."
else
    nohup "$VENV/bin/python" -m miniclaude tray >/dev/null 2>&1 &
    echo "O MiniClaude está aberto (ícone perto do relógio)."
fi
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Dica: adicione $BIN ao PATH pra usar o comando 'miniclaude'.";; esac
