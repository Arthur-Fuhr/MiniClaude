#pragma once
#include <U8g2lib.h>

#include "device_state.h"

// Faixa amarela (y 0..15) = barra de status; azul (y 16..63) = conteúdo.
void ui_draw(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, bool flash_inverted);
