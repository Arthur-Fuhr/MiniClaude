#include "button.h"

ButtonEvent Button::update(uint32_t now_ms, bool pressed) {
    if (pressed != raw_) {
        raw_ = pressed;
        raw_since_ = now_ms;
    }
    if (raw_ != stable_ && now_ms - raw_since_ >= DEBOUNCE_MS) {
        stable_ = raw_;
        if (stable_) {
            pressed_at_ = raw_since_;
            long_fired_ = false;
            very_fired_ = false;
        } else if (!long_fired_) {
            return ButtonEvent::Short;
        }
    }
    if (stable_ && !long_fired_ && now_ms - pressed_at_ >= LONG_MS) {
        long_fired_ = true;
        return ButtonEvent::Long;
    }
    if (stable_ && long_fired_ && !very_fired_ && now_ms - pressed_at_ >= VERY_LONG_MS) {
        very_fired_ = true;
        return ButtonEvent::VeryLong;
    }
    return ButtonEvent::None;
}
