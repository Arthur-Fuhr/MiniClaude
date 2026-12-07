#include "teams.h"

#include <string.h>

static void copy_str(char* dst, unsigned cap, const char* src) {
    strncpy(dst, src ? src : "", cap - 1);
    dst[cap - 1] = '\0';
}

static uint32_t hash_str(const char* s, uint32_t h) {
    while (*s) h = (h ^ (uint8_t)*s++) * 16777619u;  // FNV-1a
    return h;
}

void Teams::apply(const char* st_, const char* code_, char pr_, int unread_, const char* mt, int mi,
                  bool on, int mu, uint32_t now_ms) {
    seen = true;
    last_ms = now_ms;
    st_ = st_ ? st_ : "";
    st = !strcmp(st_, "ok") ? 'o' : !strcmp(st_, "cfg") ? 'c' : !strcmp(st_, "login") ? 'l'
       : !strcmp(st_, "admin") ? 'a' : !strcmp(st_, "err") ? 'e' : 'f';
    copy_str(code, sizeof code, st == 'l' ? code_ : "");
    pr = strchr("ABMDWO", pr_) && pr_ ? pr_ : 'O';
    uint8_t u = (uint8_t)(unread_ < 0 ? 0 : unread_ > 99 ? 99 : unread_);
    unread = st == 'o' ? u : 0;

    has_meeting = st == 'o' && mt != nullptr;
    copy_str(title, sizeof title, has_meeting ? mt : "");
    mins = (int16_t)(mi < 0 ? 0 : mi > 9999 ? 9999 : mi);
    ongoing = has_meeting && on;
    if (!has_meeting || ongoing) {
        alerted_key = 0;  // começou ou acabou: a próxima (mesmo com o mesmo nome) avisa de novo
    } else if (mins <= SOON_MIN) {
        uint32_t key = hash_str(title, 2166136261u) | 1u;  // nunca 0
        if (key != alerted_key) {
            alerted_key = key;
            alert_seq++;
        }
    }

    if (local && now_ms - local_ms < HOLD_MS) return;  // acabou de clicar: mantém o mostrado
    local = false;
    mic = (int8_t)(mu < 0 ? -1 : mu ? 1 : 0);
}

void Teams::toggle_mic(uint32_t now_ms) {
    mic = mic == 1 ? 0 : 1;
    local = true;
    local_ms = now_ms;
}

bool teams_active(const Teams& t, uint32_t now_ms) {
    return t.seen && now_ms - t.last_ms <= Teams::STALE_MS;
}

bool teams_soon(const Teams& t, uint32_t now_ms) {
    return teams_active(t, now_ms) && t.st == 'o' && t.has_meeting && !t.ongoing &&
           t.mins <= Teams::SOON_MIN;
}

bool teams_mic_off(const Teams& t, uint32_t now_ms) {
    return teams_active(t, now_ms) && t.mic == 1 && (t.ongoing || t.pr == 'M');
}

bool teams_presence_color(char pr, uint8_t& r, uint8_t& g, uint8_t& b) {
    switch (pr) {
        case 'A': r = 0; g = 200; b = 0; return true;      // verde
        case 'B': case 'M': r = 220; g = 0; b = 0; return true;  // vermelho
        case 'D': r = 160; g = 0; b = 40; return true;     // vermelho escuro
        case 'W': r = 220; g = 150; b = 0; return true;    // amarelo
        default: r = g = b = 0; return false;
    }
}

const char* teams_presence_name(char pr) {
    switch (pr) {
        case 'A': return "Disponivel";
        case 'B': return "Ocupado";
        case 'M': return "Em reuniao";
        case 'D': return "Nao incomodar";
        case 'W': return "Ausente";
        default: return "Offline";
    }
}

const char* teams_mute_line() { return "{\"t\":\"tm\",\"a\":\"mute\"}"; }
