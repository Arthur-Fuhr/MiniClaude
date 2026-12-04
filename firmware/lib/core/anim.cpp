#include "anim.h"

float approach(float cur, float target, float k) {
    float d = target - cur;
    if (d < 0.5f && d > -0.5f) return target;
    return cur + d * k;
}

char spinner_char(uint32_t now_ms) {
    static const char frames[] = {'|', '/', '-', '\\'};
    return frames[(now_ms / 150) % 4];
}

int slide_offset(uint32_t now_ms, uint32_t start_ms, uint32_t dur_ms) {
    if (dur_ms == 0 || now_ms - start_ms >= dur_ms) return 0;
    float t = (float)(now_ms - start_ms) / (float)dur_ms;  // 0..1
    float left = (1.0f - t) * (1.0f - t);                  // ease-out quadrático
    return (int)(128.0f * left + 0.5f);
}

uint8_t typed_chars(uint32_t now_ms, uint32_t start_ms, uint32_t ms_per_char, uint8_t len) {
    if ((int32_t)(now_ms - start_ms) < 0 || ms_per_char == 0) return 0;
    uint32_t n = (now_ms - start_ms) / ms_per_char + 1;
    return n > len ? len : (uint8_t)n;
}

bool pc_connected(const DeviceState& s, uint32_t now_ms) {
    return s.last_msg_ms != 0 && now_ms - s.last_msg_ms <= PC_SILENCE_MS;
}
