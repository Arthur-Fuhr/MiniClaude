#include "anim.h"

#include <cstring>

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

bool alert_visible(const DeviceState& s, uint32_t now_ms, bool booting) {
    return !booting && s.current() != nullptr && pc_connected(s, now_ms);
}

static bool claude_busy(const DeviceState& s) {
    if (s.current() || s.now_state == 'w' || s.now_state == 'a') return true;
    for (uint8_t i = 0; i < s.nsess; i++) {
        if (s.sess[i].s == 'w' || s.sess[i].s == 'a') return true;
    }
    return false;
}

bool Idle::update(const DeviceState& s, uint32_t now_ms, uint32_t after_ms) {
    if (claude_busy(s)) last_active = now_ms;
    return after_ms != 0 && now_ms - last_active > after_ms;
}

bool DoneTimeout::due(const DeviceState& s, uint32_t now_ms, uint32_t after_ms) {
    const Alert* a = s.current();
    if (!a) {
        kind = 0;
        return false;
    }
    if (kind != a->kind || strcmp(sid, a->sid) != 0) {  // alerta novo na frente: conta do zero
        strncpy(sid, a->sid, sizeof sid - 1);
        sid[sizeof sid - 1] = '\0';
        kind = a->kind;
        since = now_ms;
    }
    return after_ms != 0 && a->kind == 'd' && now_ms - since >= after_ms;
}

int marquee_offset(uint32_t now_ms, int text_w, int avail_w) {
    if (text_w <= avail_w) return 0;
    uint32_t over = (uint32_t)(text_w - avail_w);
    uint32_t walk = over * MARQUEE_MS_PER_PX;
    uint32_t t = now_ms % (2 * MARQUEE_PAUSE_MS + walk);
    if (t < MARQUEE_PAUSE_MS) return 0;
    t -= MARQUEE_PAUSE_MS;
    return t >= walk ? (int)over : (int)(t / MARQUEE_MS_PER_PX);
}

void limit_color(int16_t h5, int16_t wk, uint8_t& r, uint8_t& g, uint8_t& b) {
    int16_t m = h5 > wk ? h5 : wk;
    if (m >= 90) { r = 255; g = 0; b = 0; }
    else if (m >= 75) { r = 255; g = 150; b = 0; }
    else { r = 0; g = 0; b = 255; }
}
