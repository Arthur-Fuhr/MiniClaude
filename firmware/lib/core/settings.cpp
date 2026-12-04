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
};
}  // namespace

Settings::Settings() {
    for (uint8_t i = 0; i < SET_COUNT; i++) v[i] = DEFS[i].def;
}

const char* setting_label(uint8_t id) { return id < SET_COUNT ? DEFS[id].label : "Voltar"; }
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

void SettingsMenu::open(uint32_t now_ms) {
    mode_ = Mode::List;
    cursor_ = 0;
    last_ms_ = now_ms;
}

SettingsMenu::Action SettingsMenu::click(uint32_t now_ms) {
    last_ms_ = now_ms;
    if (mode_ == Mode::List) {
        cursor_ = (uint8_t)((cursor_ + 1) % ITEMS);
    } else if (mode_ == Mode::Edit) {
        draft_ = (uint8_t)((draft_ + 1) % setting_options(cursor_));
    }
    return Action::None;
}

SettingsMenu::Action SettingsMenu::hold(Settings& s, uint32_t now_ms) {
    last_ms_ = now_ms;
    if (mode_ == Mode::List) {
        if (cursor_ == BACK) {
            mode_ = Mode::Closed;
            return Action::Exit;
        }
        draft_ = s.v[cursor_];
        mode_ = Mode::Edit;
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
