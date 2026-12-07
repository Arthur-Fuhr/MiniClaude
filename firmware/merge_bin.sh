#!/usr/bin/env bash
# Junta bootloader + partições + app numa imagem só (gravada no endereço 0x0), pro
# atualizador do PC e pras releases do GitHub. Rode depois de "pio run -e esp32dev".
#   bash firmware/merge_bin.sh [python]   ->  firmware/.pio/build/esp32dev/miniclaude-firmware.bin
set -euo pipefail
PY="${1:-python3}"
B="$(cd "$(dirname "$0")" && pwd)/.pio/build/esp32dev"
APP0="${PLATFORMIO_CORE_DIR:-$HOME/.platformio}/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin"
"$PY" -m esptool --chip esp32 merge_bin -o "$B/miniclaude-firmware.bin" \
    --flash_mode dio --flash_freq 40m --flash_size 4MB \
    0x1000 "$B/bootloader.bin" 0x8000 "$B/partitions.bin" 0xe000 "$APP0" 0x10000 "$B/firmware.bin"
echo "$B/miniclaude-firmware.bin"
