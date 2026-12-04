#pragma once
#include <U8g2lib.h>

#include "device_state.h"

// Faixa amarela (y 0..15) = barra de status; azul (y 16..63) = conteúdo.
// Telas do ciclo do clique (alertas aparecem por cima de qualquer uma).
enum Screen : uint8_t { SCREEN_USO = 0, SCREEN_SESSOES, SCREEN_AGORA, SCREEN_RITMO, SCREEN_COUNT };

void ui_draw(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, bool flash_inverted,
             uint8_t screen);
