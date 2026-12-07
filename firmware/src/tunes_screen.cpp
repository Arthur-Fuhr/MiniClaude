// Tela "Musiquinhas" (Configurações > Extras): o MiniClaude toca melodias e dança no ritmo.
#include <Arduino.h>
#include <stdio.h>

#include "apps.h"
#include "feedback.h"
#include "mascot.h"
#include "tunes.h"
#include "tunes_screen.h"
#include "ui.h"

static TunePlayer player;
static uint8_t sel = 0;
static uint16_t beat_now = 0;

static const uint8_t BACK = TUNE_COUNT;  // última opção da lista: "Voltar"

void tunes_open() {
    player.stop();
    sel = 0;
}

bool tunes_playing() { return player.playing(); }

bool tunes_button(ButtonEvent ev, uint32_t now_ms) {
    if (player.playing()) {
        player.stop();
        feedback_set_song(false, 0, 0, 0, 0);  // saindo, o update não roda mais
        return ev != ButtonEvent::Long;
    }
    if (ev == ButtonEvent::Short) {
        sel = (sel + 1) % (TUNE_COUNT + 1);
        return true;
    }
    if (sel == BACK) return false;
    player.play(sel, now_ms + 150);  // depois do bipe do botão
    return true;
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

void tunes_update(uint32_t now_ms) {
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

void tunes_draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    if (player.playing()) {
        const Tune& t = TUNES[player.index];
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
    center(g, sel == BACK ? "" : TUNES[sel].tag, 26);
    g.setFont(u8g2_font_7x14B_tf);
    center(g, sel == BACK ? "Voltar" : TUNES[sel].name, 42);
    // bolinhas: qual música da lista (a última é o "Voltar")
    int x0 = 64 - (TUNE_COUNT + 1) * 4;
    for (uint8_t i = 0; i <= TUNE_COUNT; i++) {
        if (i == sel) g.drawBox(x0 + i * 8, 47, 4, 4);
        else g.drawFrame(x0 + i * 8, 47, 4, 4);
    }
    g.setFont(u8g2_font_5x8_tf);
    if (sel == BACK) center(g, "segure: voltar", 62);
    else center(g, c.muted ? "som mudo: so a danca" : "clique: outra  segure: tocar", 62);
}

