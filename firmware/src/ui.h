#pragma once
#include <U8g2lib.h>

#include "device_state.h"
#include "game.h"
#include "prefs.h"
#include "settings.h"

// Pedaços de tela usados pelo menu de apps e pelos apps (quem monta o quadro é o main).
// Faixa amarela (y 0..15) = barra de status; azul (y 16..63) = conteúdo.

// Telas do app Claude (o clique passa de uma pra outra).
enum ClaudeScreen : uint8_t { SCREEN_USO = 0, SCREEN_SESSOES, SCREEN_AGORA, SCREEN_RITMO, SCREEN_COUNT };

// Barra de cima: título à esquerda (anda pro lado se não cabe), "PC?", mudo e a hora.
// left_reserved = px da esquerda que o título não usa (ex.: bolinhas do menu de apps).
// right = texto no lugar da hora (ex.: tempo do round no app CS2); nullptr = a hora.
void ui_status(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const char* title,
               int left_reserved = 0, const char* right = nullptr);
// Uma tela do app Claude (título + conteúdo), deslocada dx px pra direita.
void ui_claude_screen(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, uint8_t screen,
                      int dx);
// Pedido de permissão do Claude Code (por cima de tudo): ferramenta, resumo e tempo.
void ui_permission(U8G2& g, const DeviceState& s, uint32_t now_ms);
// Pergunta de múltipla escolha do Claude (por cima de tudo): pergunta e opções em carrossel.
void ui_ask(U8G2& g, const DeviceState& s, uint32_t now_ms);
void ui_alert(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted);  // alerta da frente
// descanso: bonequinho grande dormindo; com o app Clima instalado, o tempo no canto
void ui_asleep(U8G2& g, const DeviceState& s, uint32_t now_ms);
// PC sem o programa: QR code + link da página de instalação (arthur-fuhr.github.io/MiniClaude).
void ui_install(U8G2& g, uint32_t now_ms);
void ui_disconnected(U8G2& g, uint32_t now_ms);  // PC não responde
// Menu de configurações aberto (lista ou opção sendo mudada), com a barra de cima.
void ui_settings(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const Settings& cfg,
                 const SettingsMenu& menu);
// Ajustes de um app (prefs.h): lista com valores, título na barra de cima.
void ui_prefs(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const char* title,
              const PrefsMenu& menu);
// Barrinha "segure: ajustes" enchendo enquanto o botão continua apertado (held_ms).
void ui_hold_hint(U8G2& g, uint32_t held_ms);
void ui_game(U8G2& g, const Game& game, uint32_t best, uint32_t now_ms);  // joguinho do pulo

// Animação de entrada ao ligar (BOOT_MS de duração): bonequinho cai e quica,
// "MiniClaude" é digitado e uma barrinha enche. t_ms = tempo desde que ligou.
static constexpr uint32_t BOOT_MS = 2500;
void ui_boot(U8G2& g, uint32_t t_ms);
