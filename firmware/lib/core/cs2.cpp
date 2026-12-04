#include "cs2.h"

#include <stdio.h>

void Cs2::apply(char ph_, uint8_t hp_, uint8_t ar_, bool hm_, int32_t money_, uint8_t k_,
                uint8_t hs_, uint8_t fl_, uint8_t bn_, uint8_t ct_, uint8_t tt_, char tm_,
                char bomb_, int32_t left_ms, uint32_t now_ms, int32_t rt_ms, bool rt_exact_) {
    bool phase_changed = ph_ != ph;
    if (rt_ms < 0) {
        rt_known = false;
    } else {
        // as repetições chegam com atraso variável: só acerta o relógio se mudou de fase,
        // se ainda não sabia ou se ficou mais de 1,5 s fora
        uint32_t end = now_ms + (uint32_t)rt_ms;
        int32_t diff = (int32_t)(end - rt_end_ms);
        if (!rt_known || phase_changed || rt_exact_ != rt_exact || diff > 1500 || diff < -1500)
            rt_end_ms = end;
        rt_known = true;
        rt_exact = rt_exact_;
    }
    if (phase_changed) {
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

void cs2_round_clock(const Cs2& c, uint32_t now_ms, char* out, unsigned n) {
    if (!c.rt_known) {
        snprintf(out, n, "--:--");
        return;
    }
    int32_t left = (int32_t)(c.rt_end_ms - now_ms);
    uint32_t s = left > 0 ? ((uint32_t)left + 999) / 1000 : 0;
    snprintf(out, n, "%s%lu:%02lu", c.rt_exact ? "" : "~", (unsigned long)(s / 60),
             (unsigned long)(s % 60));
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
