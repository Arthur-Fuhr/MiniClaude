// App "Música" (opcional, instalado pela janela Apps do PC): o que está tocando no PC
// (Spotify primeiro) com barra de progresso, e o botão vira controle:
//   1 clique = tocar/pausar, 2 cliques = próxima, 3 cliques = anterior, segurar = menu.
// O PC lê e controla pelos controles de mídia do Windows (pc/miniclaude/plugins/music.py).
#include <Arduino.h>
#include <stdio.h>
#include <string.h>

#include "anim.h"
#include "apps.h"
#include "music.h"
#include "ui.h"

static MultiClick clicks;
static MusicCmd shown_cmd = MusicCmd::None;  // feedback rápido do comando na tela
static bool shown_was_playing = false;
static uint32_t shown_at = 0;
static const uint32_t FEEDBACK_MS = 700;

// ---------- desenhinhos ----------

static void play_icon(U8G2& g, int x, int y, int h) {  // ▶ de altura h
    g.drawTriangle(x, y, x, y + h, x + h / 2 + 1, y + h / 2);
}

static void pause_icon(U8G2& g, int x, int y, int h) {  // ⏸
    int w = h / 3 > 2 ? h / 3 : 2;
    g.drawBox(x, y, w, h + 1);
    g.drawBox(x + w + w / 2 + 1, y, w, h + 1);
}

static void skip_icon(U8G2& g, int x, int y, int h, bool next) {  // ⏭ / ⏮
    int t = h / 2 + 1;  // largura de cada triângulo
    if (next) {
        g.drawTriangle(x, y, x, y + h, x + t, y + h / 2);
        g.drawTriangle(x + t, y, x + t, y + h, x + 2 * t, y + h / 2);
        g.drawBox(x + 2 * t, y, 2, h + 1);
    } else {
        g.drawBox(x, y, 2, h + 1);
        g.drawTriangle(x + 2 + t, y, x + 2 + t, y + h, x + 2, y + h / 2);
        g.drawTriangle(x + 2 + 2 * t, y, x + 2 + 2 * t, y + h, x + 2 + t, y + h / 2);
    }
}

// Ícone: duas notinhas unidas pela barra, balançando no ritmo.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    int b = (now_ms / 400) % 2;  // sobe e desce 1 px
    int y1 = y + b, y2 = y + 1 - b;
    g.drawFilledEllipse(x + 8, y1 + 25, 5, 4);
    g.drawFilledEllipse(x + 24, y2 + 21, 5, 4);
    g.drawBox(x + 11, y1 + 7, 2, 18);   // hastes
    g.drawBox(x + 27, y2 + 3, 2, 18);
    for (int i = 0; i < 4; i++)         // barra grossa inclinada
        g.drawLine(x + 11, y1 + 7 + i, x + 28, y2 + 3 + i);
}

// ---------- botão ----------

static void send(AppContext& c, MusicCmd cmd, uint32_t now_ms) {
    const char* line = music_cmd_line(cmd);
    if (!line || !c.state.music.has_track) return;  // nada tocando: o PC não tem o que fazer
    Serial.println(line);
    shown_cmd = cmd;
    shown_was_playing = c.state.music.playing;
    shown_at = now_ms;
}

static void open(AppContext&, uint32_t) {
    clicks.reset();
    shown_cmd = MusicCmd::None;
}

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::Long) {
        clicks.reset();  // segurar = sair, sem mandar os cliques de antes
        return AppResult::Exit;
    }
    uint8_t n = clicks.click(now_ms);
    if (n) send(c, music_cmd_for(n), now_ms);
    return AppResult::Stay;
}

static AppResult update(AppContext& c, uint32_t now_ms) {
    uint8_t n = clicks.update(now_ms);
    if (n) send(c, music_cmd_for(n), now_ms);
    return AppResult::Stay;
}

// Tocando música: a tela não dorme (se os ajustes do app deixarem).
static bool awake(const AppContext& c, uint32_t now_ms) {
    const Music& m = c.state.music;
    return music_screen_on_playing() && music_active(m, now_ms) && m.has_track && m.playing;
}

// ---------- tela ----------

static void draw_centered(U8G2& g, int y, const char* s) {
    g.drawStr((128 - g.getStrWidth(s)) / 2, y, s);
}

static void draw_no_music(U8G2& g, AppContext& c, uint32_t now_ms) {
    ui_status(g, c.state, now_ms, c.muted, "MUSICA");
    g.setFont(u8g2_font_7x14B_tf);
    draw_centered(g, 35, "ABRA O SPOTIFY");
    g.setFont(u8g2_font_6x12_tf);
    draw_centered(g, 50, "e toque uma musica");
    if (!pc_connected(c.state, now_ms)) draw_centered(g, 62, "e o MiniClaude no PC");
}

// Legenda dos comandos embaixo: "1x pausa · 2x pula · 3x volta".
static void draw_legend(U8G2& g, bool playing) {
    const char* parts[3] = {playing ? "1x pausa" : "1x toca", "2x pula", "3x volta"};
    g.setFont(u8g2_font_5x8_tf);
    const int GAP = 6;  // espaço com a bolinha no meio (cabe em 127 px)
    int w = 2 * GAP;
    for (const char* p : parts) w += g.getStrWidth(p);
    int x = (128 - w) / 2;
    for (int i = 0; i < 3; i++) {
        g.drawStr(x, 62, parts[i]);
        x += g.getStrWidth(parts[i]);
        if (i < 2) {
            g.drawBox(x + GAP / 2 - 1, 58, 2, 2);
            x += GAP;
        }
    }
}

static void draw_feedback(U8G2& g, uint32_t now_ms) {
    if (shown_cmd == MusicCmd::None || now_ms - shown_at > FEEDBACK_MS) return;
    g.setDrawColor(0);
    g.drawRBox(40, 19, 48, 30, 5);
    g.setDrawColor(1);
    g.drawRFrame(40, 19, 48, 30, 5);
    const int H = 16, Y = 26;
    switch (shown_cmd) {
        case MusicCmd::Toggle:
            if (shown_was_playing) pause_icon(g, 57, Y, H);
            else play_icon(g, 59, Y, H);
            break;
        case MusicCmd::Next: skip_icon(g, 54, Y, H, true); break;
        case MusicCmd::Prev: skip_icon(g, 54, Y, H, false); break;
        default: break;
    }
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Music& m = c.state.music;
    if (!music_active(m, now_ms) || !m.has_track) {
        draw_no_music(g, c, now_ms);
        return;
    }
    // título da música na faixa amarela (anda pro lado se não cabe)
    ui_status(g, c.state, now_ms, c.muted, m.title);

    // tocando / pausado + artista (também anda se não cabe)
    if (m.playing) play_icon(g, 0, 20, 8);
    else pause_icon(g, 0, 20, 8);
    g.setFont(u8g2_font_6x12_tf);
    const int AX = 12, AVAIL = 128 - AX;
    int w = g.getStrWidth(m.artist);
    int off = marquee_offset(now_ms - m.track_changed_ms, w, AVAIL);
    g.setClipWindow(AX, 16, 128, 32);
    g.drawStr(AX - off, 29, m.artist);
    g.setMaxClipWindow();

    // barra de progresso e tempos
    char a[8], b[8];
    uint32_t pos = music_pos_ms(m, now_ms);
    g.drawFrame(0, 33, 128, 6);
    if (m.dur_ms) {
        int fill = (int)((uint64_t)pos * 124 / m.dur_ms);
        g.drawBox(2, 35, fill, 2);
        music_time(pos, a, sizeof a);
        music_time(m.dur_ms, b, sizeof b);
        g.setFont(u8g2_font_5x8_tf);
        g.drawStr(0, 48, a);
        g.drawStr(128 - g.getStrWidth(b), 48, b);
    }
    if (!m.playing) {
        g.setFont(u8g2_font_5x8_tf);
        draw_centered(g, 48, "pausado");
    }

    draw_legend(g, m.playing);
    draw_feedback(g, now_ms);
}

const App APP_MUSIC = {"Musica", icon, open, button, update, draw, nullptr, awake, &PREFS_MUSIC};
