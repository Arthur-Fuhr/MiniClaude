#pragma once
#include <cstdint>

#include "device_state.h"

void feedback_begin();
// Buzzer e LED RGB conforme o alerta atual / estado do Claude.
// connected = false (sem conexão com o PC): LED apagado, pra não mostrar cor velha.
// alert_led = false: o LED ignora os alertas do Claude (fora do app Claude, com "Fora do app:
// Nada" nos ajustes dele).
void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted, bool connected,
                     bool alert_led = true);
// Volume das Configurações: false = buzzer sempre calado (clique, entrada, alertas).
void feedback_set_sound(bool on);
// Luz das Configurações: false = LED sempre apagado.
void feedback_set_led(uint8_t level);  // força do LED: 0 = apagado .. 255 = máximo
// Bipe de freq Hz por ms (fim de jogo etc.). Respeita o volume.
void feedback_beep(uint32_t now_ms, uint32_t freq, uint32_t ms);
// Limite (5h ou semanal) renovou: três notinhas subindo. Respeita o volume.
void feedback_renew(uint32_t now_ms);
// Bip curto de clique (o único som do aparelho).
void feedback_click(uint32_t now_ms);
// Bomba do CS2 na frente (chamar a cada volta, antes de feedback_update): enquanto ov não é
// None, LED e som são da bomba. quiet = bips calados (o LED continua).
void feedback_set_bomb(Cs2Overlay ov, uint32_t left_ms, bool quiet);
// Discord: numa call com o microfone mudo (ou surdo). O LED fica vermelho no lugar da cor do
// limite; alertas do Claude e a bomba do CS2 continuam na frente.
void feedback_set_mic_off(bool off);
// Teams: soon = reunião em até 5 min (LED roxo piscando, por cima da cor do limite e do mudo);
// presence = mostrar a cor do status (com o app Teams aberto), r/g/b = a cor.
void feedback_set_teams(bool soon, bool presence, uint8_t r, uint8_t g, uint8_t b);
// Aviso de reunião: duas notinhas. Respeita o volume.
void feedback_meeting(uint32_t now_ms);
// Musiquinhas: on = tocando; freq = nota agora (0 = pausa), r/g/b = cor da festa no LED.
// Tocando, o som e o LED são da música (só os alertas do Claude e a bomba ficam na frente).
void feedback_set_song(bool on, uint32_t freq, uint8_t r, uint8_t g, uint8_t b);
// Pedido de permissão do Claude na tela: LED laranja piscando rápido (por cima do resto).
void feedback_set_perm(bool on);
// Entrada: o LED passa vermelho → verde → azul e apaga no fim. t_ms = tempo desde que ligou.
void feedback_boot(uint32_t t_ms);
