#pragma once
#include <cstdint>

// App "Teams": status, próxima reunião e chats não lidos vindos do PC (mensagem "tm", ver
// pc/miniclaude/plugins/teams.py) e o mudo do microfone do PC (1 clique).
struct Teams {
    static constexpr uint32_t STALE_MS = 15000;  // sem mensagem há isso: PC fora
    static constexpr uint32_t HOLD_MS = 2000;    // depois do clique, o mudo mostrado vale mais
    static constexpr int16_t SOON_MIN = 5;       // aviso de reunião: 5 min antes
    static constexpr uint8_t TITLE = 25;
    static constexpr uint8_t CODE = 13;

    bool seen = false;
    uint32_t last_ms = 0;
    char st = 'f';         // 'o' ok, 'c' configurar, 'l' login (code), 'a' precisa do admin,
                           // 'e' login recusado, 'f' desligado
    char code[CODE] = "";  // código do login (microsoft.com/devicelogin)
    char pr = 'O';         // 'A' disponível, 'B' ocupado, 'M' em reunião, 'D' não incomodar,
                           // 'W' ausente, 'O' offline
    uint8_t unread = 0;
    bool has_meeting = false;
    char title[TITLE] = "";
    int16_t mins = 0;      // minutos até a reunião (0 = começou ou começa agora)
    bool ongoing = false;
    int8_t mic = -1;       // -1 não sabe, 0 ligado, 1 mudo
    uint32_t local_ms = 0;
    bool local = false;

    // Aviso de 5 min: uma vez por reunião (pelo título; zera quando ela começa ou some).
    // alert_seq muda a cada aviso.
    uint32_t alerted_key = 0;
    uint8_t alert_seq = 0;

    // st: "ok"/"cfg"/"login"/"admin"/"err"/"off". mt nullptr = sem reunião. mu -1 = não sabe.
    void apply(const char* st, const char* code, char pr, int unread, const char* mt, int mi,
               bool on, int mu, uint32_t now_ms);
    void toggle_mic(uint32_t now_ms);  // mostra na hora (o PC confirma depois)
};

bool teams_active(const Teams& t, uint32_t now_ms);        // o PC mandou algo há pouco
bool teams_soon(const Teams& t, uint32_t now_ms);          // reunião em até 5 min
bool teams_mic_off(const Teams& t, uint32_t now_ms);       // mudo numa reunião (LED vermelho)
// Cor do status pro LED (r, g, b de 0 a 255). false = sem cor (offline / sem dados).
bool teams_presence_color(char pr, uint8_t& r, uint8_t& g, uint8_t& b);
const char* teams_presence_name(char pr);
// Linha pro PC ({"t":"tm","a":"mute"}), sem o '\n'.
const char* teams_mute_line();

static constexpr uint8_t APP_BIT_TEAMS = 16;  // bit em DeviceState::apps_on ("teams")
