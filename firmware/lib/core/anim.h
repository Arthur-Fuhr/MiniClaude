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

// Letreiro: texto de text_w px numa área de avail_w px. Se não cabe, fica parado no
// começo MARQUEE_PAUSE_MS, anda 1 px a cada MARQUEE_MS_PER_PX até mostrar o fim, espera
// mais MARQUEE_PAUSE_MS e recomeça. Devolve quantos px empurrar o texto pra esquerda.
static constexpr uint32_t MARQUEE_PAUSE_MS = 1200;
static constexpr uint32_t MARQUEE_MS_PER_PX = 40;
int marquee_offset(uint32_t now_ms, int text_w, int avail_w);

// Cor do LED com o aparelho parado = o maior uso entre 5h e semanal (-1 = desconhecido):
// azul até 74%, amarelo de 75% a 89%, vermelho de 90% em diante. Verde fica só pro "pronto".
void limit_color(int16_t h5, int16_t wk, uint8_t& r, uint8_t& g, uint8_t& b);

// O PC mandou alguma coisa nos últimos 15 s?
static constexpr uint32_t PC_SILENCE_MS = 15000;
bool pc_connected(const DeviceState& s, uint32_t now_ms);

// O alerta está de fato na tela? (não está durante a entrada nem com "sem conexão" por cima).
// O clique só confirma alerta visível: não some com alerta que a pessoa não viu.
bool alert_visible(const DeviceState& s, uint32_t now_ms, bool booting);

// Descanso: depois de 5 min sem clique e sem o Claude ocupado (trabalhando, esperando
// ou com alerta), o aparelho mostra o bonequinho grande dormindo. watch_claude = false
// (outro app na tela): o Claude ocupado não segura o aparelho acordado.
struct Idle {
    static constexpr uint32_t SLEEP_AFTER_MS = 5UL * 60 * 1000;
    uint32_t last_active = 0;
    void touch(uint32_t now_ms) { last_active = now_ms; }
    // Atualiza com o estado atual e diz se deve dormir. after_ms = 0: nunca dorme.
    bool update(const DeviceState& s, uint32_t now_ms, uint32_t after_ms = SLEEP_AFTER_MS,
                bool watch_claude = true);
};

// Configuração "Pronto some": o alerta "pronto" da frente sai sozinho depois de after_ms
// (contando de quando ele chegou na frente da fila). "Esperando você" nunca sai sozinho.
struct DoneTimeout {
    char sid[9] = "";
    char kind = 0;
    uint32_t since = 0;
    // true = hora de tirar o alerta da frente (after_ms = 0: nunca).
    bool due(const DeviceState& s, uint32_t now_ms, uint32_t after_ms);
};
