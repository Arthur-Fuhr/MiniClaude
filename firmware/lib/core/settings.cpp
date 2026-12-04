#include "settings.h"

namespace {
struct SettingDef {
    const char* label;
    const char* key;  // NVS: até 15 letras
    uint8_t count;
    const char* values[4];
    uint8_t def;
};

// Uma linha por opção, na mesma ordem de SettingId.
const SettingDef DEFS[SET_COUNT] = {
    {"Volume", "volume", 2, {"Desligado", "Ligado"}, 1},
    {"Brilho", "brilho", 3, {"Baixo", "Medio", "Alto"}, 1},
    {"Luz", "luz", 2, {"Desligada", "Ligada"}, 1},
    {"Descanso", "descanso", 4, {"1 min", "5 min", "15 min", "Nunca"}, 1},
    {"Pronto some", "pronto", 3, {"Nunca", "1 min", "5 min"}, 0},
};

const uint8_t CONTRAST[] = {20, 160, 255};
const uint32_t MIN = 60000;
const uint32_t DESCANSO_MS[] = {1 * MIN, 5 * MIN, 15 * MIN, 0};
const uint32_t PRONTO_MS[] = {0, 1 * MIN, 5 * MIN};
}  // namespace

Settings::Settings() {
    for (uint8_t i = 0; i < SET_COUNT; i++) v[i] = DEFS[i].def;
}

uint8_t Settings::contrast() const { return CONTRAST[v[SET_BRILHO]]; }
uint32_t Settings::sleep_after_ms() const { return DESCANSO_MS[v[SET_DESCANSO]]; }
uint32_t Settings::done_timeout_ms() const { return PRONTO_MS[v[SET_PRONTO]]; }

const char* setting_label(uint8_t id) { return id < SET_COUNT ? DEFS[id].label : ""; }
const char* setting_key(uint8_t id) { return id < SET_COUNT ? DEFS[id].key : ""; }
uint8_t setting_options(uint8_t id) { return id < SET_COUNT ? DEFS[id].count : 0; }

const char* setting_value_text(uint8_t id, uint8_t value) {
    if (id >= SET_COUNT || value >= DEFS[id].count) return "";
    return DEFS[id].values[value];
}

uint8_t setting_sanitize(uint8_t id, int value) {
    if (id >= SET_COUNT) return 0;
    if (value < 0 || value >= DEFS[id].count) return DEFS[id].def;
    return (uint8_t)value;
}

const char* SettingsMenu::item_label(uint8_t i) const {
    if (page_ == Page::Extras) return i == EXTRA_GAME ? "Jogo do pulo" : "Voltar";
    if (i == ACCOUNT) return "Conta";
    if (i == EXTRAS) return "Extras";
    if (i == BACK) return "Voltar";
    return setting_label(i);
}

void SettingsMenu::open(uint32_t now_ms) {
    mode_ = Mode::List;
    page_ = Page::Main;
    cursor_ = 0;
    last_ms_ = now_ms;
}

SettingsMenu::Action SettingsMenu::click(uint32_t now_ms) {
    last_ms_ = now_ms;
    if (mode_ == Mode::List) {
        cursor_ = (uint8_t)((cursor_ + 1) % item_count());
    } else if (mode_ == Mode::Edit) {
        uint8_t n = cursor_ == ACCOUNT && page_ == Page::Main ? nacct_ : setting_options(cursor_);
        if (n) draft_ = (uint8_t)((draft_ + 1) % n);
    }
    return Action::None;
}

SettingsMenu::Action SettingsMenu::hold(Settings& s, uint32_t now_ms) {
    last_ms_ = now_ms;
    if (mode_ == Mode::List && page_ == Page::Extras) {
        if (cursor_ == EXTRA_GAME) return Action::Game;
        page_ = Page::Main;
        cursor_ = EXTRAS;
    } else if (mode_ == Mode::List) {
        if (cursor_ == BACK) {
            mode_ = Mode::Closed;
            return Action::Exit;
        }
        if (cursor_ == ACCOUNT) {
            if (nacct_ == 0) return Action::None;  // PC ainda não mandou as contas
            draft_ = acct_active_ >= 0 && acct_active_ < nacct_ ? (uint8_t)acct_active_ : 0;
            mode_ = Mode::Edit;
            return Action::None;
        }
        if (cursor_ == EXTRAS) {
            page_ = Page::Extras;
            cursor_ = 0;
            return Action::None;
        }
        draft_ = s.v[cursor_];
        mode_ = Mode::Edit;
    } else if (mode_ == Mode::Edit && cursor_ == ACCOUNT) {
        mode_ = Mode::List;
        return Action::Account;
    } else if (mode_ == Mode::Edit) {
        s.v[cursor_] = draft_;
        mode_ = Mode::List;
        return Action::Saved;
    }
    return Action::None;
}

bool SettingsMenu::update(uint32_t now_ms) {
    if (mode_ == Mode::Closed || now_ms - last_ms_ <= TIMEOUT_MS) return false;
    mode_ = Mode::Closed;
    return true;
}

uint8_t list_first_visible(uint8_t cursor, uint8_t count, uint8_t rows) {
    if (count <= rows || cursor < rows) return 0;
    return (uint8_t)(cursor - rows + 1);
}
