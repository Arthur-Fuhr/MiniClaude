#include "settings_store.h"

#include <Preferences.h>

static const char* NS = "miniclaude";

void settings_load(Settings& s) {
    Preferences p;
    p.begin(NS, true);  // só leitura
    for (uint8_t i = 0; i < SET_COUNT; i++) {
        // 255 = nunca gravado: setting_sanitize devolve o padrão
        s.v[i] = setting_sanitize(i, p.getUChar(setting_key(i), 255));
    }
    p.end();
}

void settings_save(const Settings& s) {
    Preferences p;
    p.begin(NS, false);
    for (uint8_t i = 0; i < SET_COUNT; i++) {
        if (p.getUChar(setting_key(i), 255) != s.v[i]) p.putUChar(setting_key(i), s.v[i]);
    }
    p.end();
}

uint32_t settings_load_best() {
    Preferences p;
    p.begin(NS, true);
    uint32_t b = p.getUInt("recorde", 0);
    p.end();
    return b;
}

void settings_save_best(uint32_t best) {
    Preferences p;
    p.begin(NS, false);
    p.putUInt("recorde", best);
    p.end();
}
