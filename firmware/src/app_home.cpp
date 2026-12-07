// App "Casa" (opcional, instalado pela janela Apps do PC): luzes, tomadas, cenas e sensores do
// Home Assistant. Clique = próximo item (o último é "Voltar"); segurar = liga/desliga, roda a
// cena, ou volta pro menu no "Voltar".
#include <Arduino.h>
#include <stdio.h>
#include <string.h>

#include "anim.h"
#include "apps.h"
#include "home.h"
#include "ui.h"

static uint8_t cursor = 0;

// Ícone: casinha com a janela acendendo e apagando.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawTriangle(x + 16, y + 2, x + 1, y + 15, x + 31, y + 15);  // telhado
    g.drawBox(x + 5, y + 15, 22, 15);                               // paredes
    g.setDrawColor(0);
    g.drawBox(x + 13, y + 21, 6, 9);                                // porta
    if ((now_ms / 800) % 2) g.drawBox(x + 7, y + 18, 4, 4);         // janela acesa/apagada
    g.setDrawColor(1);
}

static void open(AppContext&, uint32_t) { cursor = 0; }

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    Home& h = c.state.home;
    uint8_t items = (h.st == 'o' ? h.n : 0) + 1;  // + "Voltar"
    if (cursor >= items) cursor = 0;
    if (ev == ButtonEvent::Short) {
        cursor = (cursor + 1) % items;
        return AppResult::Stay;
    }
    if (ev != ButtonEvent::Long) return AppResult::Stay;
    if (cursor == items - 1) return AppResult::Exit;  // "Voltar"
    if (h.toggle(cursor, now_ms)) Serial.printf("{\"t\":\"ha\",\"a\":%u}\n", (unsigned)cursor);
    return AppResult::Stay;
}

// Ícone pequeno (9x9) do tipo do aparelho.
static void kind_icon(U8G2& g, int x, int y, char kind, bool on) {
    switch (kind) {
        case 'L':  // lâmpada
            if (on) g.drawDisc(x + 4, y + 3, 3); else g.drawCircle(x + 4, y + 3, 3);
            g.drawBox(x + 3, y + 7, 3, 2);
            break;
        case 'F':  // ventilador
            g.drawCircle(x + 4, y + 4, 4);
            g.drawLine(x + 1, y + 1, x + 7, y + 7);
            g.drawLine(x + 7, y + 1, x + 1, y + 7);
            break;
        case 'C':  // cena: estrela simples
            g.drawLine(x + 4, y, x + 4, y + 8);
            g.drawLine(x, y + 4, x + 8, y + 4);
            g.drawLine(x + 1, y + 1, x + 7, y + 7);
            g.drawLine(x + 7, y + 1, x + 1, y + 7);
            break;
        case 'R':  // script: "play"
            g.drawTriangle(x + 1, y, x + 1, y + 8, x + 8, y + 4);
            break;
        case 'T':  // termômetro
            g.drawFrame(x + 3, y, 3, 6);
            g.drawDisc(x + 4, y + 7, 2);
            break;
        default:  // tomada
            if (on) g.drawRBox(x, y, 9, 9, 2); else g.drawRFrame(x, y, 9, 9, 2);
            g.setDrawColor(on ? 0 : 1);
            g.drawVLine(x + 3, y + 2, 3);
            g.drawVLine(x + 5, y + 2, 3);
            g.setDrawColor(1);
    }
}

static void center(U8G2& g, const char* s, int y) { g.drawStr((128 - g.getStrWidth(s)) / 2, y, s); }

static void message(U8G2& g, AppContext& c, uint32_t now_ms, const char* big, const char* l1,
                    const char* l2) {
    ui_status(g, c.state, now_ms, c.muted, "Casa");
    g.setFont(u8g2_font_7x14B_tf);
    center(g, big, 33);
    g.setFont(u8g2_font_6x12_tf);
    center(g, l1, 48);
    center(g, l2, 61);
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Home& h = c.state.home;
    if (!home_active(h, now_ms)) {
        if (pc_connected(c.state, now_ms)) message(g, c, now_ms, "CASA", "esperando o", "Home Assistant");
        else message(g, c, now_ms, "SEM O PC", "Abra o MiniClaude", "no PC");
        return;
    }
    switch (h.st) {
        case 'c': message(g, c, now_ms, "CONFIGURE", "Apps > Casa", "no PC"); return;
        case 'a': message(g, c, now_ms, "TOKEN RECUSADO", "crie outro no HA", "Apps > Casa"); return;
        case 'f': message(g, c, now_ms, "SEM RESPOSTA", "o Home Assistant", "esta ligado?"); return;
        default: break;
    }
    ui_status(g, c.state, now_ms, c.muted, "Casa");
    uint8_t items = h.n + 1;
    if (cursor >= items) cursor = 0;
    const uint8_t ROWS = 4;
    uint8_t first = cursor < ROWS ? 0 : cursor - ROWS + 1;
    g.setFont(u8g2_font_6x10_tf);
    for (uint8_t r = 0; r < ROWS && first + r < items; r++) {
        uint8_t i = first + r;
        int y = 16 + r * 12;
        bool sel = i == cursor;
        if (sel) g.drawRBox(0, y, 128, 12, 2);
        g.setDrawColor(sel ? 0 : 1);
        if (i == h.n) {
            g.drawStr(14, y + 10, "Voltar");
        } else {
            const Home::Item& it = h.items[i];
            bool on = !strcmp(it.state, "on");
            kind_icon(g, 2, y + 2, it.kind, on);
            g.drawStr(14, y + 10, it.name);
            const char* st = !strcmp(it.state, "on") ? "ON" : !strcmp(it.state, "off") ? "off"
                           : it.kind == 'C' || it.kind == 'R' ? ">" : it.state;
            g.drawStr(126 - g.getStrWidth(st), y + 10, st);
        }
        g.setDrawColor(1);
    }
}

const App APP_HOME = {"Casa", icon, open, button, nullptr, draw, nullptr, nullptr, nullptr};
