#pragma once
#include <cstdint>

#include "device_state.h"

void feedback_begin();
// Buzzer e LED RGB conforme o alerta atual / estado do Claude.
// connected = false (sem conexão com o PC): LED apagado, pra não mostrar cor velha.
void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted, bool connected);
// Volume das Configurações: false = buzzer sempre calado (clique, entrada, alertas).
void feedback_set_sound(bool on);
// Luz das Configurações: false = LED sempre apagado.
void feedback_set_led(bool on);
// Bipe de freq Hz por ms (fim de jogo etc.). Respeita o volume.
void feedback_beep(uint32_t now_ms, uint32_t freq, uint32_t ms);
// Limite (5h ou semanal) renovou: três notinhas subindo. Respeita o volume.
void feedback_renew(uint32_t now_ms);
// Bip curto de clique (o único som do aparelho).
void feedback_click(uint32_t now_ms);
// Entrada: o LED passa vermelho → verde → azul e apaga no fim. t_ms = tempo desde que ligou.
void feedback_boot(uint32_t t_ms);
