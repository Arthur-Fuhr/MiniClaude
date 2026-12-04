#include "multi_click.h"

uint8_t MultiClick::click(uint32_t now_ms) {
    count_++;
    last_ms_ = now_ms;
    if (count_ >= MAX) {
        count_ = 0;
        return MAX;
    }
    return 0;
}

uint8_t MultiClick::update(uint32_t now_ms) {
    if (count_ == 0 || now_ms - last_ms_ < WINDOW_MS) return 0;
    uint8_t n = count_;
    count_ = 0;
    return n;
}
