// App "Discord" (opcional, instalado pela janela Apps do PC): canal de voz, quem está falando
// (nome invertido) e microfone/fone. Botão: 1 clique = mudo, 2 cliques = surdo, segurar = menu.
// Os dados vêm do RPC oficial do Discord pelo PC (pc/miniclaude/plugins/discord.py).
#include <Arduino.h>
#include <stdio.h>

#include "anim.h"
#include "apps.h"
#include "discord.h"
#include "multi_click.h"
#include "ui.h"

static MultiClick clicks;

// Ícone: fone de ouvido com microfone e ondinhas de som saindo (desenho próprio).
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawCircle(x + 14, y + 15, 11, U8G2_DRAW_UPPER_LEFT | U8G2_DRAW_UPPER_RIGHT);  // arco
    g.drawCircle(x + 14, y + 15, 10, U8G2_DRAW_UPPER_LEFT | U8G2_DRAW_UPPER_RIGHT);
    g.drawRBox(x + 1, y + 14, 6, 11, 2);    // concha esquerda
    g.drawRBox(x + 22, y + 14, 6, 11, 2);   // concha direita
    g.drawLine(x + 4, y + 25, x + 6, y + 29);  // haste do microfone
    g.drawLine(x + 6, y + 29, x + 12, y + 29);
    g.drawDisc(x + 14, y + 29, 2);
    uint8_t w = (now_ms / 400) % 3;  // ondinhas saindo da direita
    for (uint8_t i = 0; i <= w; i++)
        g.drawCircle(x + 27, y + 19, 3 + i * 2, U8G2_DRAW_UPPER_RIGHT | U8G2_DRAW_LOWER_RIGHT);
}

static void open(AppContext&, uint32_t) { clicks.reset(); }

static void act(AppContext& c, uint8_t n, uint32_t now_ms) {
    DiscordCmd cmd = discord_cmd_for(n);
    Discord& d = c.state.dc;
    if (cmd == DiscordCmd::None || !discord_active(d, now_ms) || d.st != 'o') return;
    Serial.println(discord_cmd_line(cmd));
    if (cmd == DiscordCmd::Mute) d.toggle_mute(now_ms);
    else d.toggle_deaf(now_ms);
}

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::Long) {
        clicks.reset();
        return AppResult::Exit;
    }
    uint8_t n = clicks.click(now_ms);
    if (n) act(c, n, now_ms);
    return AppResult::Stay;
}

static AppResult update(AppContext& c, uint32_t now_ms) {
    uint8_t n = clicks.update(now_ms);
    if (n) act(c, n, now_ms);
    return AppResult::Stay;
}

// Microfone 9x14 em (x, y). off = com risco.
static void draw_mic(U8G2& g, int x, int y, bool off) {
    g.drawRBox(x + 2, y, 5, 9, 2);
    g.drawLine(x, y + 6, x + 1, y + 9);
    g.drawLine(x + 8, y + 6, x + 7, y + 9);
    g.drawLine(x + 1, y + 9, x + 4, y + 11);
    g.drawLine(x + 7, y + 9, x + 4, y + 11);
    g.drawVLine(x + 4, y + 11, 3);
    g.drawHLine(x + 2, y + 13, 5);
    if (off) {
        g.drawLine(x - 1, y, x + 9, y + 13);
        g.drawLine(x, y, x + 10, y + 13);
    }
}

// Fone 12x12 em (x, y). off = com risco.
static void draw_phones(U8G2& g, int x, int y, bool off) {
    g.drawCircle(x + 6, y + 6, 5, U8G2_DRAW_UPPER_LEFT | U8G2_DRAW_UPPER_RIGHT);
    g.drawBox(x, y + 6, 3, 6);
    g.drawBox(x + 10, y + 6, 3, 6);
    if (off) {
        g.drawLine(x - 1, y, x + 12, y + 12);
        g.drawLine(x, y, x + 13, y + 12);
    }
}

// Coluna da direita (x 98..127): microfone e fone; invertidos quando desligados.
static void draw_controls(U8G2& g, const Discord& d) {
    bool mic_off = d.mute || d.deaf;
    if (mic_off) g.drawRBox(100, 18, 26, 22, 3);
    else g.drawRFrame(100, 18, 26, 22, 3);
    g.setDrawColor(mic_off ? 0 : 1);
    draw_mic(g, 108, 22, mic_off);
    g.setDrawColor(1);
    if (d.deaf) g.drawRBox(100, 42, 26, 22, 3);
    else g.drawRFrame(100, 42, 26, 22, 3);
    g.setDrawColor(d.deaf ? 0 : 1);
    draw_phones(g, 106, 47, d.deaf);
    g.setDrawColor(1);
}

static void center(U8G2& g, const char* s, int y) { g.drawStr((128 - g.getStrWidth(s)) / 2, y, s); }

static void draw_message(U8G2& g, AppContext& c, uint32_t now_ms, const char* big, const char* l1,
                         const char* l2) {
    ui_status(g, c.state, now_ms, c.muted, "Discord");
    g.setFont(u8g2_font_7x14B_tf);
    center(g, big, 33);
    g.setFont(u8g2_font_6x12_tf);
    center(g, l1, 48);
    center(g, l2, 61);
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Discord& d = c.state.dc;
    if (!discord_active(d, now_ms)) {
        if (pc_connected(c.state, now_ms)) draw_message(g, c, now_ms, "ABRA O DISCORD", "e entre numa", "call de voz");
        else draw_message(g, c, now_ms, "SEM O PC", "Abra o MiniClaude", "no PC");
        return;
    }
    switch (d.st) {
        case 'f': draw_message(g, c, now_ms, "ABRA O DISCORD", "no PC", ""); return;
        case 'a': draw_message(g, c, now_ms, "AUTORIZE", "a janelinha do", "Discord no PC"); return;
        case 'e': draw_message(g, c, now_ms, "NAO AUTORIZOU", "Veja Apps > Discord", "no PC"); return;
        case 'c': draw_message(g, c, now_ms, "CONFIGURE", "Apps > Discord", "no PC"); return;
        default: break;
    }

    if (!d.in_call) {
        ui_status(g, c.state, now_ms, c.muted, "Discord");
        g.setFont(u8g2_font_7x14B_tf);
        g.drawStr(4, 36, "fora de");
        g.drawStr(4, 52, "call");
        draw_controls(g, d);
        return;
    }

    ui_status(g, c.state, now_ms, c.muted, d.ch);
    g.setFont(u8g2_font_6x10_tf);
    uint8_t rows = d.nusers;
    bool more = d.total > rows || rows > 4;
    if (rows > 4) rows = more ? 3 : 4;  // 4 linhas; a última vira "+N" se tem mais gente
    if (d.nusers == 0) g.drawStr(2, 36, "ninguem");
    for (uint8_t i = 0; i < rows; i++) {
        int y = 18 + i * 11;
        if (i < d.nspeak) {  // falando: nome invertido
            g.drawRBox(0, y, 96, 11, 2);
            g.setDrawColor(0);
        }
        g.drawStr(3, y + 9, d.users[i]);
        g.setDrawColor(1);
    }
    if (more && d.total > rows) {
        char buf[12];
        snprintf(buf, sizeof buf, "+%u", (unsigned)(d.total - rows));
        g.drawStr(3, 18 + rows * 11 + 9, buf);
    }
    draw_controls(g, d);
}

const App APP_DISCORD = {"Discord", icon, open, button, update, draw, nullptr};
