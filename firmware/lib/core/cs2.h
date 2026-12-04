#pragma once
#include <cstdint>

// Estado do CS2 vindo do PC (mensagem "cs2", ver pc/miniclaude/plugins/cs2.py).
// Jogando, o jogo só manda os dados do próprio jogador; a bomba é contada aqui a partir do
// "left" (ms que faltavam quando o PC mandou), sem depender de mais mensagens.
struct Cs2 {
    static constexpr uint32_t STALE_MS = 15000;   // sem mensagem há isso: "abra o CS2"
    static constexpr uint32_t BOMB_MS = 40000;
    static constexpr uint32_t DEFUSED_SHOW_MS = 3000;
    static constexpr uint32_t EXPLODED_SHOW_MS = 2000;
    static constexpr uint32_t ZERO_SHOW_MS = 3000;  // bomba em 0 mas o PC ainda não disse nada

    bool seen = false;
    uint32_t last_ms = 0;
    char ph = '-';       // 'f' compra, 'l' valendo, 'o' fim do round, 'w' aquecimento, '-' fora
    char prev_ph = '-';
    uint32_t ph_changed_ms = 0;
    uint8_t hp = 0, ar = 0;
    bool hm = false;     // capacete
    int32_t money = 0;
    uint8_t k = 0, hs = 0;  // kills e headshots no round
    uint8_t fl = 0, bn = 0; // flash e fogo (0..255)
    uint8_t ct = 0, tt = 0; // placar
    char tm = '-';          // 'C' / 'T'
    char bomb = '-';        // '-' nada, 'p' plantada, 'd' desarmada, 'e' explodiu
    uint32_t bomb_end_ms = 0;
    uint32_t bomb_changed_ms = 0;
    uint16_t bomb_seq = 0;  // muda a cada bomba plantada (o "calar" vale só pra ela)
    // Tempo da fase (compra / round / fim), contado aqui a partir do "rt" do PC.
    bool rt_known = false;
    bool rt_exact = false;  // veio do jogo; false = estimado pelo modo
    uint32_t rt_end_ms = 0;

    // Aplica uma mensagem já lida. left_ms < 0 = não veio.
    void apply(char ph, uint8_t hp, uint8_t ar, bool hm, int32_t money, uint8_t k, uint8_t hs,
               uint8_t fl, uint8_t bn, uint8_t ct, uint8_t tt, char tm, char bomb, int32_t left_ms,
               uint32_t now_ms, int32_t rt_ms = -1, bool rt_exact = false);
};

enum class Cs2Overlay : uint8_t { None, Planted, Defused, Exploded };

bool cs2_active(const Cs2& c, uint32_t now_ms);           // recebeu algo há pouco
uint32_t cs2_bomb_left_ms(const Cs2& c, uint32_t now_ms);  // 0 se não está plantada
// Tempo do round como no jogo: "1:23", "~1:23" (estimado), "--:--" (não sei).
void cs2_round_clock(const Cs2& c, uint32_t now_ms, char* out, unsigned n);
Cs2Overlay cs2_overlay(const Cs2& c, uint32_t now_ms);     // tela cheia da bomba agora?
// Intervalo entre os bips da bomba: 1 s com 40 s faltando, acelera até 150 ms no fim.
uint32_t cs2_beep_period_ms(uint32_t left_ms);

// Apps opcionais (mensagem "apps"): bit de cada um em DeviceState::apps_on.
static constexpr uint8_t APP_BIT_CS2 = 1;
static constexpr uint8_t APP_BIT_MUSIC = 2;

// Quais apps aparecem no menu. bits[i] = bit do app i (0 = sempre aparece).
// Escreve os índices visíveis em out (na ordem) e devolve quantos.
uint8_t visible_apps(const uint8_t* bits, uint8_t n, uint8_t on_mask, uint8_t* out);
