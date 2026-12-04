#pragma once
#include <cstdint>

#include "device_state.h"

// Funções puras das animações (testadas no PC com `pio test -e native`).

// Anda uma fração k do caminho até o alvo; perto o bastante, encaixa no alvo.
float approach(float cur, float target, float k);

// Spinner de texto: | / - \ trocando a cada 150 ms.
char spinner_char(uint32_t now_ms);

// Deslocamento da tela nova ao trocar: 128 px → 0 em `dur` ms, desacelerando no fim.
int slide_offset(uint32_t now_ms, uint32_t start_ms, uint32_t dur_ms);

// Quantas letras já "digitou" (efeito de máquina de escrever).
uint8_t typed_chars(uint32_t now_ms, uint32_t start_ms, uint32_t ms_per_char, uint8_t len);

// O PC mandou alguma coisa nos últimos 15 s?
static constexpr uint32_t PC_SILENCE_MS = 15000;
bool pc_connected(const DeviceState& s, uint32_t now_ms);
