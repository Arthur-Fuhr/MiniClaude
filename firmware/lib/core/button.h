#pragma once
#include <cstdint>

enum class ButtonEvent { None, Short, Long };

// Debounce de 30 ms. Long dispara uma vez ao chegar a 1500 ms segurando;
// Short dispara ao soltar se ficou menos que isso.
class Button {
public:
    static constexpr uint32_t DEBOUNCE_MS = 30;
    static constexpr uint32_t LONG_MS = 1500;

    ButtonEvent update(uint32_t now_ms, bool pressed);

private:
    bool raw_ = false;
    uint32_t raw_since_ = 0;
    bool stable_ = false;
    uint32_t pressed_at_ = 0;
    bool long_fired_ = false;
};
