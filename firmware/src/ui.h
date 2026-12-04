#pragma once
#include <U8g2lib.h>

#include "device_state.h"
#include "game.h"
#include "settings.h"

// Faixa amarela (y 0..15) = barra de status; azul (y 16..63) = conteúdo.
// Telas do ciclo do clique (alertas aparecem por cima de qualquer uma).
enum Screen : uint8_t { SCREEN_USO = 0, SCREEN_SESSOES, SCREEN_AGORA, SCREEN_RITMO, SCREEN_CONFIG, SCREEN_COUNT };

// Quadro da tela atual. Prioridade: sem conexão com o PC > alerta > tela do ciclo.
// slide_start_ms = quando a tela mudou (ela entra deslizando da direita).
// asleep = descanso (bonequinho grande dormindo), abaixo de "sem conexão" e de alerta.
// Menu de configurações aberto (ou o joguinho, game != nullptr) fica por cima de tudo:
// o botão está mexendo nele. best = recorde do jogo.
void ui_draw(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, uint8_t screen,
             uint32_t slide_start_ms, bool asleep, const Settings& cfg, const SettingsMenu& menu,
             const Game* game, uint32_t best);

// Animação de entrada ao ligar (BOOT_MS de duração): bonequinho cai e quica,
// "MiniClaude" é digitado e uma barrinha enche. t_ms = tempo desde que ligou.
static constexpr uint32_t BOOT_MS = 2500;
void ui_boot(U8G2& g, uint32_t t_ms);
