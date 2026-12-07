#pragma once
#include <cstdint>

// App "Casa": aparelhos do Home Assistant vindos do PC (mensagem "ha", ver
// pc/miniclaude/plugins/homeassistant.py). Segurar = liga/desliga (ou roda a cena).
struct Home {
    static constexpr uint32_t STALE_MS = 60000;
    static constexpr uint8_t MAX_ITEMS = 10;
    static constexpr uint32_t HOLD_MS = 3000;  // depois de mexer, vale o que o aparelho mostra

    struct Item {
        char name[15];
        char kind;      // L luz, S tomada/interruptor, F ventilador, C cena, R script, T sensor
        char state[9];  // "on" / "off" / "23.5C" / "" (cena)
    };

    bool seen = false;
    uint32_t last_ms = 0;
    char st = 'c';  // 'o' ok, 'c' configurar, 'a' token recusado, 'f' HA fora do ar
    Item items[MAX_ITEMS] = {};
    uint8_t n = 0;
    int8_t local_i = -1;   // item mexido há pouco (mostra o novo estado até o PC confirmar)
    uint32_t local_ms = 0;
    char local_state[9] = "";

    // Começa uma mensagem nova (status) e depois add() pra cada item.
    void begin(const char* st, uint32_t now_ms);
    void add(const char* name, char kind, const char* state, uint32_t now_ms);
    // Segurou no item i: mostra já o estado novo (luz/tomada inverte). false = não faz nada.
    bool toggle(uint8_t i, uint32_t now_ms);
};

bool home_active(const Home& h, uint32_t now_ms);
bool home_actionable(char kind);  // dá pra apertar (sensor não)

static constexpr uint8_t APP_BIT_HOME = 64;  // bit em DeviceState::apps_on ("homeassistant")
