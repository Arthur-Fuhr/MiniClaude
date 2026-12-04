#include "ui.h"

#include <time.h>

#include "config.h"
#include "format.h"
#include "mascot.h"

static const int BAR_W = 60;

static void clock_text(const DeviceState& s, uint32_t now_ms, char* out, size_t n) {
    if (s.epoch_at_ms == 0) {
        snprintf(out, n, "--:--");
        return;
    }
    time_t t = (time_t)(s.epoch_at_ms + (int64_t)((now_ms - s.epoch_set_ms) / 1000) + s.tz);
    struct tm tmv;
    gmtime_r(&t, &tmv);
    snprintf(out, n, "%02d:%02d", tmv.tm_hour, tmv.tm_min);
}

static void draw_muted_icon(U8G2& g, int x) {
    // alto-falante com um X
    g.drawBox(x, 5, 3, 4);
    g.drawTriangle(x + 3, 7, x + 7, 2, x + 7, 12);
    g.drawLine(x + 9, 4, x + 13, 10);
    g.drawLine(x + 9, 10, x + 13, 4);
}

static void draw_status(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const char* title) {
    g.setFont(u8g2_font_6x12_tf);
    char clk[8];
    clock_text(s, now_ms, clk, sizeof clk);
    g.drawStr(128 - g.getStrWidth(clk), 11, clk);
    // título cortado pra caber antes da hora (nomes de sessão podem ser longos)
    char t[32];
    strncpy(t, title, sizeof t - 1);
    t[sizeof t - 1] = '\0';
    int avail = 128 - g.getStrWidth(clk) - 4;
    size_t n = strlen(t);
    while (n > 0 && g.getStrWidth(t) > avail) t[--n] = '\0';
    g.drawStr(0, 11, t);
    int x = 128 - g.getStrWidth(clk) - 4;
    if (now_ms - s.last_msg_ms > PC_TIMEOUT_MS || s.last_msg_ms == 0) {
        x -= g.getStrWidth("PC?");
        g.drawStr(x, 11, "PC?");
        x -= 4;
    }
    if (muted) draw_muted_icon(g, x - 14);
}

static void draw_bar_line(U8G2& g, int dx, int y, const char* label, int16_t pct) {
    g.drawStr(dx, y, label);
    int bx = dx + 24;
    g.drawFrame(bx, y - 8, BAR_W, 8);
    if (pct > 0) {
        int w = (pct > 100 ? 100 : pct) * (BAR_W - 2) / 100;
        g.drawBox(bx + 1, y - 7, w, 6);
    }
    std::string p = format_pct(pct);
    g.drawStr(128 - g.getStrWidth(p.c_str()) - (2 - dx), y, p.c_str());
}

static void draw_usage(U8G2& g, const DeviceState& s, int dx) {
    g.setFont(u8g2_font_6x12_tf);
    draw_bar_line(g, dx, 30, "5h", s.h5);
    draw_bar_line(g, dx, 45, "Sem", s.wk);
    char line[32];
    snprintf(line, sizeof line, "Hoje %s  rst %s", format_tokens(s.tok).c_str(),
             format_duration(s.rst).c_str());
    g.drawStr(dx, 60, line);
}

static void draw_centered(U8G2& g, int y, const char* txt) {
    g.drawStr((128 - g.getStrWidth(txt)) / 2, y, txt);
}

static void draw_alert(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, bool inverted) {
    const Alert* a = s.current();
    if (inverted) {
        g.setDrawColor(1);
        g.drawBox(0, 0, 128, 64);
        g.setDrawColor(0);
    }
    // "pronto": o nome do projeto vai na barra de cima e o PRONTO! fica grande embaixo
    draw_status(g, s, now_ms, muted, a->kind == 'w' ? "ESPERANDO VOCE" : a->proj);
    char more[6] = "";
    if (s.qlen > 1) snprintf(more, sizeof more, "+%u", s.qlen - 1);
    if (a->kind == 'd') {
        // bonequinho pulando à esquerda, PRONTO! bem grande à direita
        mascot_draw(g, 4, 59, now_ms);
        const int tx = 30, tw = 128 - tx;
        g.setFont(u8g2_font_logisoso18_tr);
        if (g.getStrWidth("PRONTO!") > tw) g.setFont(u8g2_font_helvB14_tr);
        int w = g.getStrWidth("PRONTO!");
        g.drawStr(tx + (tw - w) / 2, 50, "PRONTO!");
        g.setFont(u8g2_font_6x12_tf);
        if (more[0]) g.drawStr(128 - g.getStrWidth(more), 62, more);
    } else {
        // nome da sessão (até 24 letras): fonte grande se couber, senão menor e cortado
        char name[sizeof a->proj];
        strncpy(name, a->proj, sizeof name - 1);
        name[sizeof name - 1] = '\0';
        g.setFont(u8g2_font_7x14B_tf);
        if (g.getStrWidth(name) > 128) g.setFont(u8g2_font_6x12_tf);
        size_t n = strlen(name);
        while (n > 0 && g.getStrWidth(name) > 128) name[--n] = '\0';
        draw_centered(g, 38, name);
        g.setFont(u8g2_font_6x12_tf);
        draw_centered(g, 58, "aperte o botao");
        if (more[0]) g.drawStr(0, 58, more);
    }
    g.setDrawColor(1);
}

static void draw_sessions(U8G2& g, const DeviceState& s, int dx) {
    g.setFont(u8g2_font_6x12_tf);
    if (s.nsess == 0) {
        g.drawStr(dx, 38, "nenhuma sessao");
        return;
    }
    for (uint8_t i = 0; i < s.nsess; i++) {
        const DeviceState::Session& x = s.sess[i];
        int y = 29 + i * 15;
        char sym[2] = {x.s == 'w' ? '>' : x.s == 'a' ? '!' : x.s == 'd' ? '*' : '-', 0};
        g.drawStr(dx, y, sym);
        std::string t = format_duration(x.ago);
        int tw = g.getStrWidth(t.c_str());
        // nome cortado pra não encostar no tempo
        char name[sizeof x.n];
        strncpy(name, x.n, sizeof name - 1);
        name[sizeof name - 1] = '\0';
        int avail = 128 - tw - 4 - (dx + 8);
        size_t n = strlen(name);
        while (n > 0 && g.getStrWidth(name) > avail) name[--n] = '\0';
        g.drawStr(dx + 8, y, name);
        g.drawStr(128 - tw, y, t.c_str());
    }
}

static void draw_agora(U8G2& g, const DeviceState& s, int dx) {
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(dx, 29, s.now_name[0] ? s.now_name : "-");
    g.drawStr(dx, 44, s.now_act[0] ? s.now_act : "Nenhuma sessao");
    if (s.now_name[0]) {
        std::string ago = "ha " + format_duration(s.now_since);
        g.drawStr(dx, 59, ago.c_str());
    }
}

static void draw_ritmo(U8G2& g, const DeviceState& s, int dx) {
    g.setFont(u8g2_font_6x12_tf);
    for (int i = 0; i < 3; i++) g.drawStr(dx, 29 + i * 15, s.pace[i]);
}

void ui_draw(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, bool flash_inverted,
             uint8_t screen) {
    g.clearBuffer();
    g.setFontMode(1);
    if (s.current()) {
        draw_alert(g, s, now_ms, muted, flash_inverted && s.current()->kind == 'w');
    } else {
        int dx = (now_ms / 60000UL) % 3;  // anda 0..2 px por minuto, contra marcas na tela
        switch (screen) {
            case SCREEN_SESSOES:
                draw_status(g, s, now_ms, muted, "SESSOES");
                draw_sessions(g, s, dx);
                break;
            case SCREEN_AGORA:
                draw_status(g, s, now_ms, muted, "AGORA");
                draw_agora(g, s, dx);
                break;
            case SCREEN_RITMO:
                draw_status(g, s, now_ms, muted, "RITMO");
                draw_ritmo(g, s, dx);
                break;
            default:
                draw_status(g, s, now_ms, muted, "USO");
                draw_usage(g, s, dx);
        }
    }
    g.sendBuffer();
}
