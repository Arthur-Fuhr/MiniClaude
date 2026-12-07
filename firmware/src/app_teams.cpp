// App "Teams" (opcional, instalado pela janela Apps do PC): seu status, a próxima reunião e
// quantos chats têm mensagem nova. Botão: 1 clique = muta/desmuta o microfone do PC,
// segurar = menu. Os dados vêm do Microsoft Graph pelo PC (pc/miniclaude/plugins/teams.py).
#include <Arduino.h>
#include <stdio.h>
#include <string.h>

#include "anim.h"
#include "apps.h"
#include "teams.h"
#include "ui.h"

// Ícone: duas pessoas e um balão de conversa com reticências (desenho próprio).
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawDisc(x + 8, y + 14, 4);             // cabeça da pessoa da frente
    g.drawRBox(x + 2, y + 20, 13, 10, 3);     // corpo
    g.drawCircle(x + 18, y + 13, 3);          // pessoa de trás
    g.drawRFrame(x + 14, y + 19, 10, 11, 3);
    g.drawRFrame(x + 14, y + 1, 17, 11, 3);   // balão
    g.drawLine(x + 17, y + 11, x + 15, y + 14);
    uint8_t dots = (now_ms / 400) % 4;        // reticências "digitando"
    for (uint8_t i = 0; i < dots && i < 3; i++) g.drawBox(x + 18 + i * 4, y + 6, 2, 2);
}

static void open(AppContext&, uint32_t) {}

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::Long) return AppResult::Exit;
    Teams& t = c.state.tm;
    if (ev == ButtonEvent::Short && teams_active(t, now_ms) && t.mic >= 0) {
        Serial.println(teams_mute_line());
        t.toggle_mic(now_ms);
    }
    return AppResult::Stay;
}

static void center(U8G2& g, const char* s, int y) { g.drawStr((128 - g.getStrWidth(s)) / 2, y, s); }

static void draw_message(U8G2& g, AppContext& c, uint32_t now_ms, const char* big, const char* l1,
                         const char* l2) {
    ui_status(g, c.state, now_ms, c.muted, "Teams");
    g.setFont(u8g2_font_7x14B_tf);
    center(g, big, 33);
    g.setFont(u8g2_font_6x12_tf);
    center(g, l1, 48);
    center(g, l2, 61);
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

// Bolinha do status: cheia = disponível/ocupado/reunião; com traço = não incomodar;
// vazia = ausente/offline.
static void draw_presence_dot(U8G2& g, int cx, int cy, char pr) {
    if (pr == 'A' || pr == 'B' || pr == 'M') g.drawDisc(cx, cy, 5);
    else g.drawCircle(cx, cy, 5);
    if (pr == 'D') g.drawBox(cx - 3, cy - 1, 7, 3);
    if (pr == 'W') {  // relógio
        g.drawVLine(cx, cy - 3, 4);
        g.drawLine(cx, cy, cx + 2, cy + 2);
    }
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Teams& t = c.state.tm;
    if (!teams_active(t, now_ms)) {
        if (pc_connected(c.state, now_ms)) draw_message(g, c, now_ms, "TEAMS", "esperando o PC", "");
        else draw_message(g, c, now_ms, "SEM O PC", "Abra o MiniClaude", "no PC");
        return;
    }
    switch (t.st) {
        case 'c': draw_message(g, c, now_ms, "CONFIGURE", "Apps > Teams", "no PC"); return;
        case 'a': draw_message(g, c, now_ms, "PECA AO TI", "aprovar o app", "MiniClaude"); return;
        case 'e': draw_message(g, c, now_ms, "LOGIN RECUSADO", "tentando de novo", "em 1 minuto"); return;
        case 'f': draw_message(g, c, now_ms, "TEAMS", "desligado", ""); return;
        case 'l':
            ui_status(g, c.state, now_ms, c.muted, "Entrar no Teams");
            g.setFont(u8g2_font_5x8_tf);
            center(g, "microsoft.com/devicelogin", 26);
            g.setFont(u8g2_font_9x15B_tf);
            center(g, t.code, 45);
            g.setFont(u8g2_font_5x8_tf);
            center(g, "digite o codigo la", 60);
            return;
        default: break;
    }

    ui_status(g, c.state, now_ms, c.muted, "Teams");
    // status
    draw_presence_dot(g, 7, 25, t.pr);
    g.setFont(u8g2_font_7x14B_tf);
    g.drawStr(16, 30, teams_presence_name(t.pr));
    // microfone (só quando o PC sabe dele)
    if (t.mic >= 0) {
        if (t.mic == 1) g.drawRBox(110, 17, 17, 18, 3);
        else g.drawRFrame(110, 17, 17, 18, 3);
        g.setDrawColor(t.mic == 1 ? 0 : 1);
        draw_mic(g, 114, 19, t.mic == 1);
        g.setDrawColor(1);
    }
    // chats
    char buf[32];
    g.setFont(u8g2_font_6x10_tf);
    if (t.unread == 0) snprintf(buf, sizeof buf, "Nenhum chat novo");
    else snprintf(buf, sizeof buf, "%u chat%s novo%s", (unsigned)t.unread, t.unread > 1 ? "s" : "",
                  t.unread > 1 ? "s" : "");
    g.drawStr(2, 45, buf);
    // reunião: invertida (e piscando) quando falta pouco
    if (!t.has_meeting) {
        g.drawStr(2, 60, "Sem reuniao hoje");
        return;
    }
    char when[12];
    if (t.ongoing) snprintf(when, sizeof when, "agora");
    else if (t.mins < 60) snprintf(when, sizeof when, "%um", (unsigned)t.mins);
    else snprintf(when, sizeof when, "%uh%02u", (unsigned)(t.mins / 60), (unsigned)(t.mins % 60));
    bool soon = teams_soon(t, now_ms);
    bool inv = t.ongoing || (soon && (now_ms / 500) % 2 == 0);
    if (inv) {
        g.drawRBox(0, 50, 128, 14, 2);
        g.setDrawColor(0);
    }
    int ww = g.getStrWidth(when);
    char title[Teams::TITLE];
    snprintf(title, sizeof title, "%s", t.title);
    while (title[0] && g.getStrWidth(title) > 128 - ww - 10) title[strlen(title) - 1] = '\0';
    g.drawStr(2, 60, title);
    g.drawStr(126 - ww, 60, when);
    g.setDrawColor(1);
}

// Reunião começando ou em andamento: a tela não dorme.
static bool awake(const AppContext& c, uint32_t now_ms) {
    const Teams& t = c.state.tm;
    return teams_soon(t, now_ms) || (teams_active(t, now_ms) && t.ongoing);
}

const App APP_TEAMS = {"Teams", icon, open, button, nullptr, draw, nullptr, awake, nullptr};
