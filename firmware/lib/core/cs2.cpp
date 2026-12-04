#include "cs2.h"

void Cs2::apply(char ph_, uint8_t hp_, uint8_t ar_, bool hm_, int32_t money_, uint8_t k_,
                uint8_t hs_, uint8_t fl_, uint8_t bn_, uint8_t ct_, uint8_t tt_, char tm_,
                char bomb_, int32_t left_ms, uint32_t now_ms) {
    if (ph_ != ph) {
        prev_ph = ph;
        ph = ph_;
        ph_changed_ms = now_ms;
    }
    hp = hp_; ar = ar_; hm = hm_; money = money_; k = k_; hs = hs_; fl = fl_; bn = bn_;
    ct = ct_; tt = tt_; tm = tm_;
    if (bomb_ == 'p') {
        // só a primeira mensagem de "plantada" acerta o relógio: as repetições (heartbeat)
        // chegam com atraso variável e fariam o número pular
        if (bomb != 'p') {
            uint32_t left = left_ms < 0 ? BOMB_MS : (uint32_t)left_ms;
            if (left > BOMB_MS) left = BOMB_MS;
            bomb_end_ms = now_ms + left;
            bomb_changed_ms = now_ms;
            bomb_seq++;
        }
    } else if (bomb_ != bomb) {
        bomb_changed_ms = now_ms;
    }
    bomb = bomb_;
    seen = true;
    last_ms = now_ms;
}

bool cs2_active(const Cs2& c, uint32_t now_ms) {
    return c.seen && now_ms - c.last_ms <= Cs2::STALE_MS;
}

uint32_t cs2_bomb_left_ms(const Cs2& c, uint32_t now_ms) {
    if (c.bomb != 'p') return 0;
    int32_t left = (int32_t)(c.bomb_end_ms - now_ms);
    return left > 0 ? (uint32_t)left : 0;
}

Cs2Overlay cs2_overlay(const Cs2& c, uint32_t now_ms) {
    if (!cs2_active(c, now_ms)) return Cs2Overlay::None;
    uint32_t since = now_ms - c.bomb_changed_ms;
    switch (c.bomb) {
        case 'p':
            // passou do zero e o PC não disse nada: mostra 0 um pouco e some
            if (cs2_bomb_left_ms(c, now_ms) == 0 && now_ms - c.bomb_end_ms > Cs2::ZERO_SHOW_MS)
                return Cs2Overlay::None;
            return Cs2Overlay::Planted;
        case 'd': return since < Cs2::DEFUSED_SHOW_MS ? Cs2Overlay::Defused : Cs2Overlay::None;
        case 'e': return since < Cs2::EXPLODED_SHOW_MS ? Cs2Overlay::Exploded : Cs2Overlay::None;
        default: return Cs2Overlay::None;
    }
}

uint32_t cs2_beep_period_ms(uint32_t left_ms) {
    if (left_ms > Cs2::BOMB_MS) left_ms = Cs2::BOMB_MS;
    return 150 + (uint32_t)((uint64_t)left_ms * 850 / Cs2::BOMB_MS);
}

uint8_t visible_apps(const uint8_t* bits, uint8_t n, uint8_t on_mask, uint8_t* out) {
    uint8_t m = 0;
    for (uint8_t i = 0; i < n; i++) {
        if (bits[i] == 0 || (bits[i] & on_mask)) out[m++] = i;
    }
    return m;
}
