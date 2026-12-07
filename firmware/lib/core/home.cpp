#include "home.h"

#include <string.h>

static void copy_str(char* dst, unsigned cap, const char* src) {
    strncpy(dst, src ? src : "", cap - 1);
    dst[cap - 1] = '\0';
}

void Home::begin(const char* st_, uint32_t now_ms) {
    seen = true;
    last_ms = now_ms;
    st_ = st_ ? st_ : "";
    st = !strcmp(st_, "ok") ? 'o' : !strcmp(st_, "auth") ? 'a' : !strcmp(st_, "off") ? 'f' : 'c';
    n = 0;
}

void Home::add(const char* name, char kind, const char* state, uint32_t now_ms) {
    if (n >= MAX_ITEMS) return;
    Item& it = items[n];
    copy_str(it.name, sizeof it.name, name);
    it.kind = kind && strchr("LSFCRT", kind) ? kind : 'S';
    copy_str(it.state, sizeof it.state, state);
    // mexeu há pouco: o PC ainda pode mandar o estado velho
    if (local_i == (int8_t)n && now_ms - local_ms < HOLD_MS) copy_str(it.state, sizeof it.state, local_state);
    n++;
}

bool Home::toggle(uint8_t i, uint32_t now_ms) {
    if (i >= n || !home_actionable(items[i].kind)) return false;
    Item& it = items[i];
    if (it.kind != 'C' && it.kind != 'R')
        copy_str(it.state, sizeof it.state, strcmp(it.state, "on") ? "on" : "off");
    local_i = (int8_t)i;
    local_ms = now_ms;
    copy_str(local_state, sizeof local_state, it.state);
    return true;
}

bool home_active(const Home& h, uint32_t now_ms) {
    return h.seen && now_ms - h.last_ms <= Home::STALE_MS;
}

bool home_actionable(char kind) { return kind != 'T'; }
