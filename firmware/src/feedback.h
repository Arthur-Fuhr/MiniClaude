#pragma once
#include <cstdint>

#include "device_state.h"

void feedback_begin();
// Buzzer e LED RGB conforme o alerta atual / estado do Claude.
void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted);
// Bip curto de clique (o único som do aparelho).
void feedback_click(uint32_t now_ms);
