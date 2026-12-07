// App "Musiquinhas": o MiniClaude toca melodias no buzzer e dança no ritmo.
// Lista: clique = próxima música, segurar = tocar. Tocando: clique = para, segurar = menu.
#include <Arduino.h>
#include <stdio.h>

#include "apps.h"
#include "feedback.h"
#include "mascot.h"
#include "tunes.h"
#include "ui.h"

static TunePlayer player;
static uint8_t sel = 0;
static uint16_t beat_now = 0;

// Ícone: duas colcheias ligadas, balançando.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    int b = (now_ms / 300) % 2;
    g.drawDisc(x + 8, y + 24 - b, 4);
    g.drawDisc(x + 22, y + 21 + b, 4);
    g.drawBox(x + 11, y + 6 - b, 2, 18);
    g.drawBox(x + 25, y + 3 + b, 2, 18);
    g.drawLine(x + 11, y + 6 - b, x + 26, y + 3 + b);
    g.drawLine(x + 11, y + 7 - b, x + 26, y + 4 + b);
    g.drawLine(x + 11, y + 8 - b, x + 26, y + 5 + b);
}

static void open(AppContext&, uint32_t) { player.stop(); }

static AppResult button(AppContext&, ButtonEvent ev, uint32_t now_ms) {
    if (player.playing()) {
        player.stop();
        feedback_set_song(false, 0, 0, 0, 0);  // saindo do app o update não roda mais
        return ev == ButtonEvent::Long ? AppResult::Exit : AppResult::Stay;
    }
    if (ev == ButtonEvent::Short) sel = (sel + 1) % TUNE_COUNT;
    else if (ev == ButtonEvent::Long) player.play(sel, now_ms + 150);  // depois do bipe do botão
    return AppResult::Stay;
}

// Cores da festa pro LED, trocando a cada tempo.
static void party_color(uint16_t beat, uint8_t& r, uint8_t& g, uint8_t& b) {
    static const uint8_t C[6][3] = {{255, 0, 0}, {255, 120, 0}, {0, 220, 0},
                                    {0, 120, 255}, {160, 0, 255}, {255, 0, 140}};
    const uint8_t* c = C[beat % 6];
    r = c[0];
    g = c[1];
    b = c[2];
}

static AppResult update(AppContext&, uint32_t now_ms) {
    uint32_t f = 0;
    uint16_t beat = 0;
    if (player.step(now_ms, f, beat)) {
        beat_now = beat;
        uint8_t r, g, b;
        party_color(beat, r, g, b);
        feedback_set_song(true, f, r, g, b);
    } else {
        feedback_set_song(false, 0, 0, 0, 0);
    }
    return AppResult::Stay;
}

static void center(U8G2& g, const char* s, int y) { g.drawStr((128 - g.getStrWidth(s)) / 2, y, s); }

// Notinhas subindo dos lados enquanto toca.
static void draw_notes(U8G2& g, uint32_t now_ms) {
    for (int i = 0; i < 4; i++) {
        uint32_t t = (now_ms + i * 700) % 2800;
        int y = 62 - (int)(t * 44 / 2800);
        int x = i % 2 ? 100 + (i * 7) % 18 : 6 + (i * 5) % 18;
        if (y < 18) continue;
        g.drawDisc(x, y, 2);
        g.drawVLine(x + 2, y - 7, 7);
        g.drawLine(x + 2, y - 7, x + 5, y - 5);
    }
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Tune& t = TUNES[player.playing() ? player.index : sel];
    if (player.playing()) {
        ui_status(g, c.state, now_ms, c.muted, t.name);
        draw_notes(g, now_ms);
        mascot_dance(g, 53, 54, now_ms, beat_now);
        // barra de progresso no rodapé
        int w = player.progress(now_ms) * 124 / 1000;
        g.drawFrame(2, 59, 124, 4);
        g.drawBox(2, 59, w, 4);
        return;
    }
    ui_status(g, c.state, now_ms, c.muted, "Musiquinhas");
    g.setFont(u8g2_font_6x10_tf);
    center(g, t.tag, 26);
    g.setFont(u8g2_font_7x14B_tf);
    center(g, t.name, 42);
    // bolinhas: qual música da lista
    int x0 = 64 - TUNE_COUNT * 4;
    for (uint8_t i = 0; i < TUNE_COUNT; i++) {
        if (i == sel) g.drawBox(x0 + i * 8, 47, 4, 4);
        else g.drawFrame(x0 + i * 8, 47, 4, 4);
    }
    g.setFont(u8g2_font_5x8_tf);
    center(g, c.muted ? "som mudo: so a danca" : "clique: outra  segure: tocar", 62);
}

static bool busy() { return player.playing(); }  // tocando: alertas e descanso esperam

static bool awake(const AppContext&, uint32_t) { return player.playing(); }

const App APP_TUNES = {"Musiquinhas", icon, open, button, update, draw, busy, awake, nullptr};
