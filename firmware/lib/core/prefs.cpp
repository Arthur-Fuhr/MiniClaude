#include "prefs.h"

#include <stdio.h>
#include <string.h>

namespace {
const uint32_t MIN = 60000;
const uint32_t DESCANSO_MS[] = {1 * MIN, 5 * MIN, 15 * MIN, 0};
const uint32_t PRONTO_MS[] = {0, 1 * MIN, 5 * MIN};

#define DESCANSO(def, old) {"Descanso", "descanso", 4, {"1 min", "5 min", "15 min", "Nunca"}, def, old}

const OptionDef CLAUDE_DEFS[] = {
    DESCANSO(1, "descanso"),  // aproveita o "Descanso" que era geral
    {"Pronto some", "pronto", 3, {"Nunca", "1 min", "5 min"}, 0, "pronto"},
    // alertas sempre aparecem só aqui dentro; fora do app: o LED avisa ou nada
    {"Fora do app", "fora", 2, {"So LED", "Nada"}, 0, nullptr},
};
const OptionDef CS2_DEFS[] = {
    DESCANSO(3, nullptr),  // jogando: sempre ligado
    {"Bip da bomba", "bip", 2, {"Desligado", "Ligado"}, 1, nullptr},
};
const OptionDef MUSIC_DEFS[] = {
    DESCANSO(1, nullptr),
    {"Tocando", "tocando", 2, {"Tela acesa", "Descansa"}, 0, nullptr},
};
}  // namespace

AppPrefs PREFS_CLAUDE = {"cl", CLAUDE_DEFS, 3, {}};
AppPrefs PREFS_CS2 = {"cs", CS2_DEFS, 2, {}};
AppPrefs PREFS_MUSIC = {"mu", MUSIC_DEFS, 2, {}};

static void reset(AppPrefs& p) {
    for (uint8_t i = 0; i < p.n; i++) p.v[i] = p.defs[i].def;
}

void prefs_reset_all() {
    reset(PREFS_CLAUDE);
    reset(PREFS_CS2);
    reset(PREFS_MUSIC);
}

// começa com os padrões (antes de ler a memória e nos testes)
static struct Init { Init() { prefs_reset_all(); } } init_;

int prefs_find(const AppPrefs& p, const char* key) {
    for (uint8_t i = 0; i < p.n; i++) {
        if (!strcmp(p.defs[i].key, key)) return i;
    }
    return -1;
}

uint8_t prefs_sanitize(const AppPrefs& p, uint8_t i, int value) {
    if (i >= p.n) return 0;
    if (value < 0 || value >= p.defs[i].count) return p.defs[i].def;
    return (uint8_t)value;
}

void prefs_nvs_key(const AppPrefs& p, uint8_t i, char* out, unsigned n) {
    snprintf(out, n, "%s_%s", p.id, i < p.n ? p.defs[i].key : "");
}

static uint8_t value(const AppPrefs& p, const char* key, uint8_t fallback) {
    int i = prefs_find(p, key);
    return i < 0 ? fallback : p.v[i];
}

uint32_t prefs_sleep_ms(const AppPrefs& p) {
    int i = prefs_find(p, "descanso");
    return i < 0 ? 5 * MIN : DESCANSO_MS[p.v[i]];
}

uint32_t claude_done_timeout_ms() { return PRONTO_MS[value(PREFS_CLAUDE, "pronto", 0)]; }
bool claude_led_outside() { return value(PREFS_CLAUDE, "fora", 0) == 0; }
bool cs2_bomb_beep_on() { return value(PREFS_CS2, "bip", 1) != 0; }
bool music_screen_on_playing() { return value(PREFS_MUSIC, "tocando", 0) == 0; }

// ---------- menu ----------

void PrefsMenu::open(AppPrefs& p, uint32_t now_ms) {
    p_ = &p;
    cursor_ = 0;
    editing_ = false;
    last_ms_ = now_ms;
}

PrefsMenu::Action PrefsMenu::click(uint32_t now_ms) {
    if (!p_) return Action::None;
    last_ms_ = now_ms;
    if (editing_) draft_ = (uint8_t)((draft_ + 1) % p_->defs[cursor_].count);
    else cursor_ = (uint8_t)((cursor_ + 1) % item_count());
    return Action::None;
}

PrefsMenu::Action PrefsMenu::hold(uint32_t now_ms) {
    if (!p_) return Action::None;
    last_ms_ = now_ms;
    if (editing_) {
        p_->v[cursor_] = draft_;
        editing_ = false;
        return Action::Saved;
    }
    if (cursor_ == p_->n) {  // Voltar
        p_ = nullptr;
        return Action::Exit;
    }
    draft_ = p_->v[cursor_];
    editing_ = true;
    return Action::None;
}

bool PrefsMenu::update(uint32_t now_ms) {
    if (!p_ || now_ms - last_ms_ <= TIMEOUT_MS) return false;
    p_ = nullptr;
    editing_ = false;
    return true;
}

const char* PrefsMenu::item_label(uint8_t i) const {
    if (!p_ || i > p_->n) return "";
    return i == p_->n ? "Voltar" : p_->defs[i].label;
}

const char* PrefsMenu::item_value(uint8_t i) const {
    if (!p_ || i >= p_->n) return nullptr;
    uint8_t v = editing_ && i == cursor_ ? draft_ : p_->v[i];
    return p_->defs[i].values[v];
}
