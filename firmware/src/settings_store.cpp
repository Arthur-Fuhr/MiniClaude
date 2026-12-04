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

static void prefs_load(Preferences& p, AppPrefs& a) {
    char key[20];
    for (uint8_t i = 0; i < a.n; i++) {
        prefs_nvs_key(a, i, key, sizeof key);
        int v = p.getUChar(key, 255);
        // nunca gravado: aproveita a chave de antes (ex.: o "Descanso" que era geral)
        if (v == 255 && a.defs[i].old_key) v = p.getUChar(a.defs[i].old_key, 255);
        a.v[i] = prefs_sanitize(a, i, v);
    }
}

void prefs_load_all() {
    Preferences p;
    p.begin(NS, true);
    prefs_load(p, PREFS_CLAUDE);
    prefs_load(p, PREFS_CS2);
    prefs_load(p, PREFS_MUSIC);
    p.end();
}

void prefs_save(const AppPrefs& a) {
    Preferences p;
    p.begin(NS, false);
    char key[20];
    for (uint8_t i = 0; i < a.n; i++) {
        prefs_nvs_key(a, i, key, sizeof key);
        if (p.getUChar(key, 255) != a.v[i]) p.putUChar(key, a.v[i]);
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
