// App "CS2" (opcional, instalado pela janela Apps do PC): vida, colete, dinheiro, kills do
// round e placar. A bomba plantada aparece em tela cheia por cima de tudo (cs2_bomb_draw).
// Segurar = volta pro menu. Os dados vêm da Game State Integration oficial do jogo.
#include <stdio.h>
#include <string.h>

#include "anim.h"
#include "apps.h"
#include "cs2.h"
#include "ui.h"

static uint16_t quiet_seq = 0;  // bomba (bomb_seq) que a pessoa mandou calar

void cs2_quiet(const Cs2& c) { quiet_seq = c.bomb_seq; }
bool cs2_is_quiet(const Cs2& c) { return quiet_seq == c.bomb_seq && c.bomb_seq != 0; }

// Ícone: C4 com fios e a luzinha piscando.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawRFrame(x + 1, y + 10, 30, 20, 3);
    g.drawRFrame(x + 2, y + 11, 28, 18, 2);
    g.drawBox(x + 5, y + 14, 14, 7);   // visorzinho
    g.setDrawColor(0);
    g.drawBox(x + 7, y + 16, 2, 3);
    g.drawBox(x + 11, y + 16, 2, 3);
    g.drawBox(x + 15, y + 16, 2, 3);
    g.setDrawColor(1);
    for (int i = 0; i < 3; i++) g.drawBox(x + 6 + i * 5, y + 23, 3, 3);  // teclinhas
    if ((now_ms / 500) % 2 == 0) g.drawDisc(x + 25, y + 17, 2);
    else g.drawCircle(x + 25, y + 17, 2);
    g.drawLine(x + 8, y + 10, x + 10, y + 3);  // fios
    g.drawLine(x + 10, y + 3, x + 16, y + 6);
    g.drawLine(x + 20, y + 10, x + 22, y + 2);
}

static void open(AppContext&, uint32_t) {}

static AppResult button(AppContext&, ButtonEvent ev, uint32_t) {
    return ev == ButtonEvent::Long ? AppResult::Exit : AppResult::Stay;
}

static void score_title(const Cs2& c, char* out, size_t n) {
    if (c.tm == 'T') snprintf(out, n, "T %u x %u CT", c.tt, c.ct);
    else snprintf(out, n, "CT %u x %u T", c.ct, c.tt);
}

static void draw_cross(U8G2& g, int x, int y) {  // cruz da vida, 9x9
    g.drawBox(x + 3, y, 3, 9);
    g.drawBox(x, y + 3, 9, 3);
}

static void draw_shield(U8G2& g, int x, int y, bool helmet) {  // colete, 8x10
    g.drawLine(x, y, x + 7, y);
    g.drawLine(x, y, x, y + 5);
    g.drawLine(x + 7, y, x + 7, y + 5);
    g.drawLine(x, y + 5, x + 3, y + 9);
    g.drawLine(x + 7, y + 5, x + 4, y + 9);
    if (helmet) g.drawBox(x + 2, y + 2, 4, 4);
}

static void draw_no_game(U8G2& g, AppContext& c, uint32_t now_ms) {
    ui_status(g, c.state, now_ms, c.muted, "CS2");
    g.setFont(u8g2_font_7x14B_tf);
    const char* t = "ABRA O CS2";
    g.drawStr((128 - g.getStrWidth(t)) / 2, 33, t);
    g.setFont(u8g2_font_6x12_tf);
    const char* l1 = "Entre numa partida";
    const char* l2 = pc_connected(c.state, now_ms) ? "ou num treino" : "e o MiniClaude no PC";
    g.drawStr((128 - g.getStrWidth(l1)) / 2, 48, l1);
    g.drawStr((128 - g.getStrWidth(l2)) / 2, 61, l2);
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Cs2& s = c.state.cs2;
    if (!cs2_active(s, now_ms)) {
        draw_no_game(g, c, now_ms);
        return;
    }
    if (s.fl > 110) {  // flash: tela branca (o fim pisca)
        if (s.fl > 170 || (now_ms / 120) % 2 == 0) {
            g.drawBox(0, 0, 128, 64);
            return;
        }
    }
    char title[24], clock[12];
    score_title(s, title, sizeof title);
    cs2_round_clock(s, now_ms, clock, sizeof clock);  // tempo do round no lugar da hora
    ui_status(g, c.state, now_ms, c.muted, title, 0, clock);

    // começou o round: "VALENDO!" grande por 1,5 s
    if (s.ph == 'l' && s.prev_ph == 'f' && now_ms - s.ph_changed_ms < 1500) {
        g.drawBox(0, 18, 128, 46);
        g.setDrawColor(0);
        g.setFont(u8g2_font_helvB14_tr);
        g.drawStr((128 - g.getStrWidth("VALENDO!")) / 2, 48, "VALENDO!");
        g.setDrawColor(1);
        return;
    }

    // vida grande à esquerda
    char buf[16];
    if (s.hp == 0 && (s.ph == 'l' || s.ph == 'o')) {
        g.setFont(u8g2_font_7x14B_tf);
        g.drawStr(4, 42, "MORTO");
    } else {
        draw_cross(g, 2, 26);
        g.setFont(u8g2_font_logisoso22_tn);
        snprintf(buf, sizeof buf, "%u", s.hp);
        g.drawStr(14, 46, buf);
        if (s.hp > 0 && s.hp <= 20 && (now_ms / 400) % 2) g.drawFrame(0, 20, 60, 30);  // pouca vida
    }

    // coluna da direita: colete, dinheiro, kills
    g.setFont(u8g2_font_6x12_tf);
    draw_shield(g, 66, 20, s.hm);
    snprintf(buf, sizeof buf, "%u", s.ar);
    g.drawStr(78, 30, buf);
    snprintf(buf, sizeof buf, "$%ld", (long)s.money);
    g.drawStr(66, 44, buf);
    snprintf(buf, sizeof buf, "Kills %u", s.k);  // kills neste round
    g.drawStr(66, 57, buf);
    if (s.hs > 0) {  // quantas foram de headshot, pequeno do lado
        int x = 66 + g.getStrWidth(buf) + 3;
        g.setFont(u8g2_font_5x8_tf);
        snprintf(buf, sizeof buf, "%uHS", s.hs);
        g.drawStr(x, 57, buf);
        g.setFont(u8g2_font_6x12_tf);
    }

    // fase do round embaixo à esquerda
    const char* ph = s.ph == 'f' ? "COMPRA" : s.ph == 'l' ? "VALENDO" : s.ph == 'o' ? "FIM"
                   : s.ph == 'w' ? "AQUECIMENTO" : "";
    if (s.bn > 0 && (now_ms / 250) % 2) ph = "FOGO!";
    g.drawStr(2, 62, ph);
}

const App APP_CS2 = {"CS2", icon, open, button, nullptr, draw, nullptr, nullptr, &PREFS_CS2};

// ---------- bomba em tela cheia (por cima de tudo) ----------

void cs2_bomb_draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Cs2& s = c.state.cs2;
    Cs2Overlay ov = cs2_overlay(s, now_ms);
    if (ov == Cs2Overlay::Exploded) {
        bool inv = (now_ms / 150) % 2 == 0;
        if (inv) g.drawBox(0, 0, 128, 64);
        g.setDrawColor(inv ? 0 : 1);
        g.setFont(u8g2_font_logisoso32_tr);
        g.drawStr((128 - g.getStrWidth("BOOM")) / 2, 50, "BOOM");
        g.setDrawColor(1);
        return;
    }
    if (ov == Cs2Overlay::Defused) {
        ui_status(g, c.state, now_ms, c.muted, "BOMBA");
        g.setFont(u8g2_font_helvB14_tr);
        g.drawStr((128 - g.getStrWidth("DESARMADA")) / 2, 40, "DESARMADA");
        g.setFont(u8g2_font_6x12_tf);
        g.drawStr((128 - g.getStrWidth("ufa!")) / 2, 58, "ufa!");
        return;
    }

    uint32_t left = cs2_bomb_left_ms(s, now_ms);
    const char* title = left < 5000 ? "JA ERA" : left < 10000 ? "SEM KIT NAO DA" : "BOMBA!";
    bool blink = left < 10000 && (now_ms / 250) % 2 == 0;
    if (blink) {  // faixa de cima piscando invertida no fim
        g.drawBox(0, 0, 128, 15);
        g.setDrawColor(0);
    }
    g.setFont(u8g2_font_7x14B_tf);
    g.drawStr((128 - g.getStrWidth(title)) / 2, 12, title);
    g.setDrawColor(1);
    if (cs2_is_quiet(s) || c.muted || !cs2_bomb_beep_on()) {  // alto-falante com X: bip calado
        g.drawBox(2, 23, 3, 4);
        g.drawTriangle(5, 25, 9, 20, 9, 30);
        g.drawLine(11, 22, 15, 28);
        g.drawLine(11, 28, 15, 22);
    }

    char buf[8];
    if (left < 10000) snprintf(buf, sizeof buf, "%lu.%lu", (unsigned long)(left / 1000),
                               (unsigned long)(left % 1000 / 100));
    else snprintf(buf, sizeof buf, "%lu", (unsigned long)((left + 999) / 1000));
    g.setFont(u8g2_font_logisoso32_tn);
    g.drawStr((128 - g.getStrWidth(buf)) / 2, 54, buf);

    int w = (int)((uint64_t)left * 124 / Cs2::BOMB_MS);  // barra que esvazia
    g.drawFrame(0, 58, 128, 6);
    g.drawBox(2, 60, w, 2);
}
