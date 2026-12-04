#pragma once
#include <cstdint>

enum class ButtonEvent { None, Short, Long, VeryLong };

// Debounce de 30 ms. Long dispara uma vez ao chegar a 1500 ms segurando; continuando a
// segurar, VeryLong dispara uma vez aos 3000 ms (abre os ajustes do app).
// Short dispara ao soltar se ficou menos que LONG_MS.
class Button {
public:
    static constexpr uint32_t DEBOUNCE_MS = 30;
    static constexpr uint32_t LONG_MS = 1500;
    static constexpr uint32_t VERY_LONG_MS = 3000;

    ButtonEvent update(uint32_t now_ms, bool pressed);
    // Há quanto tempo está apertado (0 = solto). Pra desenhar a barrinha do "segure".
    uint32_t held_ms(uint32_t now_ms) const { return stable_ ? now_ms - pressed_at_ : 0; }

private:
    bool raw_ = false;
    uint32_t raw_since_ = 0;
    bool stable_ = false;
    uint32_t pressed_at_ = 0;
    bool long_fired_ = false;
    bool very_fired_ = false;
};
