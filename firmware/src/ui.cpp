#include "ui.h"

#include "weather_draw.h"
#include "install_qr.h"

#include <math.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#include "anim.h"
#include "button.h"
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

void ui_status(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const char* title,
               int left_reserved, const char* right) {
    g.setFont(u8g2_font_6x12_tf);
    char clk[12];
    if (right) snprintf(clk, sizeof clk, "%s", right);
    else clock_text(s, now_ms, clk, sizeof clk);
    g.drawStr(128 - g.getStrWidth(clk), 11, clk);
    int x = 128 - g.getStrWidth(clk) - 4;
    if (now_ms - s.last_msg_ms > PC_TIMEOUT_MS || s.last_msg_ms == 0) {
        x -= g.getStrWidth("PC?");
        g.drawStr(x, 11, "PC?");
        x -= 4;
    }
    if (muted) {
        x -= 14;
        draw_muted_icon(g, x);
        x -= 2;
    }
    // título antes dos ícones e da hora; se não cabe, anda pro lado (letreiro) pra ler inteiro
    int avail = x - 2 - left_reserved;
    if (avail <= 0 || !title[0]) return;
    int w = g.getStrWidth(title);
    int off = marquee_offset(now_ms, w, avail);
    g.setClipWindow(left_reserved, 0, left_reserved + avail, 16);
    g.drawStr(left_reserved - off, 11, title);
    g.setMaxClipWindow();
}

// pct < 0 = desconhecido ("--%"). pct é float pra barra encher suavemente.
static void draw_bar_line(U8G2& g, int dx, int y, const char* label, float pct) {
    g.drawStr(dx, y, label);
    int bx = dx + 24;
    g.drawFrame(bx, y - 8, BAR_W, 8);
    if (pct > 0) {
        int w = (int)((pct > 100 ? 100 : pct) * (BAR_W - 2) / 100);
        g.drawBox(bx + 1, y - 7, w, 6);
    }
    std::string p = format_pct(pct < 0 ? -1 : (int16_t)(pct + 0.5f));
    g.drawStr(128 - g.getStrWidth(p.c_str()) - (2 - dx), y, p.c_str());
}

// Valores mostrados "andam" até o valor real a cada quadro (barras enchendo, números contando).
static float shown_h5 = -1, shown_wk = -1, shown_tok = 0;

static float animate_pct(float shown, int16_t target) {
    if (target < 0) return -1;
    return approach(shown < 0 ? 0 : shown, (float)target, 0.2f);
}

static void draw_usage(U8G2& g, const DeviceState& s, int dx) {
    shown_h5 = animate_pct(shown_h5, s.h5);
    shown_wk = animate_pct(shown_wk, s.wk);
    shown_tok = approach(shown_tok, (float)s.tok, 0.2f);
    g.setFont(u8g2_font_6x12_tf);
    char line[32];
    if (s.no_login) {
        snprintf(line, sizeof line, "Hoje %s tokens", format_tokens((uint64_t)shown_tok).c_str());
        g.drawStr(dx, 30, line);
        g.drawStr(dx, 45, "Conecte sua conta:");
        g.drawStr(dx, 60, "icone da bandeja");
        return;
    }
    draw_bar_line(g, dx, 30, "5h", shown_h5);
    draw_bar_line(g, dx, 45, "Sem", shown_wk);
    snprintf(line, sizeof line, "Hoje %s  rst %s", format_tokens((uint64_t)shown_tok).c_str(),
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
    ui_status(g, s, now_ms, muted, a->kind == 'w' ? "ESPERANDO VOCE" : a->proj);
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
        // bonequinho acenando com "?" à esquerda; nome da sessão e a dica à direita
        mascot_wave(g, 4, 59, now_ms);
        const int tx = 30, tw = 128 - tx;
        char name[sizeof a->proj];
        strncpy(name, a->proj, sizeof name - 1);
        name[sizeof name - 1] = '\0';
        g.setFont(u8g2_font_7x14B_tf);
        if (g.getStrWidth(name) > tw) g.setFont(u8g2_font_6x12_tf);
        size_t n = strlen(name);
        while (n > 0 && g.getStrWidth(name) > tw) name[--n] = '\0';
        g.drawStr(tx + (tw - g.getStrWidth(name)) / 2, 38, name);
        g.setFont(u8g2_font_6x12_tf);
        g.drawStr(tx + (tw - g.getStrWidth("responda no app")) / 2, 56, "responda no app");
        if (more[0]) g.drawStr(128 - g.getStrWidth(more), 62, more);
    }
    g.setDrawColor(1);
}

static void draw_sessions(U8G2& g, const DeviceState& s, int dx, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    if (s.nsess == 0) {
        g.drawStr(dx, 38, "nenhuma sessao");
        return;
    }
    bool blink_on = (now_ms / 400) % 2 == 0;
    for (uint8_t i = 0; i < s.nsess; i++) {
        const DeviceState::Session& x = s.sess[i];
        int y = 29 + i * 15;
        // trabalhando = spinner girando; esperando = "!" piscando; pronto = "*"; parado = "-"
        char c = x.s == 'w' ? spinner_char(now_ms) : x.s == 'a' ? (blink_on ? '!' : ' ')
                 : x.s == 'd' ? '*' : '-';
        char sym[2] = {c, 0};
        g.drawStr(dx, y, sym);
        std::string t = format_duration(x.ago);
        int tw = g.getStrWidth(t.c_str());
        // nome cortado pra não encostar no tempo
        char name[sizeof x.n];
        strncpy(name, x.n, sizeof name - 1);
        name[sizeof name - 1] = '\0';
        int avail = 128 - tw - 4 - 10;  // largura fixa (sem o deslize): o nome não "pisca"
        size_t n = strlen(name);
        while (n > 0 && g.getStrWidth(name) > avail) name[--n] = '\0';
        g.drawStr(dx + 8, y, name);
        g.drawStr(dx + 126 - tw, y, t.c_str());  // margem de 2 px, igual às barras
    }
}

static void draw_agora(U8G2& g, const DeviceState& s, int dx, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(dx, 29, s.now_name[0] ? s.now_name : "-");
    const char* act = s.now_act[0] ? s.now_act : "Nenhuma sessao";
    g.drawStr(dx, 44, act);
    bool working = s.now_state == 'w';
    if (working) {  // reticências animadas depois da ação, se couber
        int x = dx + g.getStrWidth(act);
        uint8_t dots = (now_ms / 400) % 4;
        for (uint8_t i = 0; i < dots && x + 6 <= 128; i++, x += 4) g.drawBox(x + 1, 42, 2, 2);
    }
    if (s.now_name[0]) {
        std::string ago = "ha " + format_duration(s.now_since);
        g.drawStr(dx, 59, ago.c_str());
    }
    // bonequinho pequeno no canto: digitando enquanto trabalha, dormindo parado
    if (working) mascot_typing(g, dx + 110, 62, now_ms);
    else mascot_small_sleep(g, dx + 110, 62, now_ms);
}

static void draw_ritmo(U8G2& g, const DeviceState& s, int dx, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(dx, 29, s.pace[0]);
    // vai estourar em menos de 30 min: a previsão pisca, invertida
    if (s.pace_warn && (now_ms / 500) % 2 == 0) {
        g.drawBox(dx, 34, g.getStrWidth(s.pace[1]) + 2, 13);
        g.setDrawColor(0);
        g.drawStr(dx + 1, 44, s.pace[1]);
        g.setDrawColor(1);
    } else {
        g.drawStr(dx + 1, 44, s.pace[1]);
    }
    g.drawStr(dx, 59, s.pace[2]);
}

// Menu aberto: 3 linhas por vez; o cursor (faixa invertida) desliza até a linha escolhida.
// Na opção sendo mudada, o valor fica entre setinhas que piscam.
static float shown_cursor_y = 18;

static void draw_menu(U8G2& g, const Settings& cfg, const SettingsMenu& m, const DeviceState& s,
                      uint32_t now_ms) {
    const uint8_t ROWS = 3;
    const uint8_t count = m.item_count();
    uint8_t first = list_first_visible(m.cursor(), count, ROWS);
    float target = 18 + (m.cursor() - first) * 15;
    shown_cursor_y = approach(shown_cursor_y, target, 0.4f);
    g.setFont(u8g2_font_6x12_tf);
    g.drawBox(0, (int)shown_cursor_y, 126, 14);
    bool editing = m.mode() == SettingsMenu::Mode::Edit;
    for (uint8_t r = 0; r < ROWS && first + r < count; r++) {
        uint8_t id = first + r;
        int y = 29 + r * 15;
        bool sel = id == m.cursor();
        g.setDrawColor(2);  // XOR: texto escuro em cima da faixa, claro fora dela
        g.drawStr(3, y, m.item_label(id));
        bool is_acct = m.page() == SettingsMenu::Page::Main && id == SettingsMenu::ACCOUNT;
        if (m.item_is_setting(id) || is_acct) {
            const char* val;
            if (is_acct) {  // conta ativa (ou a que está sendo escolhida); "--" sem PC/contas
                int8_t k = sel && editing ? (int8_t)m.draft() : s.acct_active;
                val = k >= 0 && k < s.nacct ? s.acct[k].n : "--";
            } else {
                val = setting_value_text(id, sel && editing ? m.draft() : cfg.v[id]);
            }
            int w = g.getStrWidth(val);
            int x = 123 - w;
            if (sel && editing) {
                x -= 6;
                if ((now_ms / 300) % 2 == 0) {  // setinhas piscando: "dá pra mudar"
                    g.drawTriangle(x - 6, y - 4, x - 2, y - 7, x - 2, y - 1);
                    g.drawTriangle(x + w + 6, y - 4, x + w + 2, y - 7, x + w + 2, y - 1);
                }
            }
            g.drawStr(x, y, val);
        }
        g.setDrawColor(1);
    }
    // barrinha de rolagem quando tiver mais opções do que cabe
    if (count > ROWS) {
        int h = 46 * ROWS / count;
        g.drawBox(127, 17 + 46 * first / count, 1, h);
    }
}

// ---------- joguinho do pulo ----------
static const int GAME_FLOOR = 62;  // pés no chão (linha do chão em 63)

// "Bug": besourinho de 8x6 (antenas, corpo, olho, perninhas). Dois bugs = w 16.
static void draw_bug(U8G2& g, int x) {
    int top = GAME_FLOOR - 5;
    g.drawPixel(x + 1, top);
    g.drawPixel(x + 6, top);
    g.drawBox(x + 2, top + 1, 4, 1);
    g.drawBox(x + 1, top + 2, 6, 3);
    g.setDrawColor(0);
    g.drawPixel(x + 2, top + 2);  // olho
    g.drawVLine(x + 4, top + 2, 3);  // risco nas costas
    g.setDrawColor(1);
    g.drawPixel(x, top + 5);
    g.drawPixel(x + 3, top + 5);
    g.drawPixel(x + 5, top + 5);
    g.drawPixel(x + 7, top + 5);
}

// Bloco de erro "!" de 6x10.
static void draw_erro(U8G2& g, int x) {
    int top = GAME_FLOOR - 9;
    g.drawRBox(x, top, 6, 10, 1);
    g.setDrawColor(0);
    g.drawBox(x + 2, top + 2, 2, 4);
    g.drawBox(x + 2, top + 7, 2, 1);
    g.setDrawColor(1);
}

static void draw_game(U8G2& g, const Game& game, uint32_t best, uint32_t now_ms) {
    // faixa amarela: pontos e recorde
    g.setFont(u8g2_font_6x12_tf);
    char txt[24];
    snprintf(txt, sizeof txt, "%lu", (unsigned long)game.score());
    g.drawStr(0, 11, txt);
    snprintf(txt, sizeof txt, "REC %lu", (unsigned long)best);
    g.drawStr(128 - g.getStrWidth(txt), 11, txt);

    // chão com pedrinhas passando
    g.drawHLine(0, 63, 128);
    int off = (int)game.distance() % 128;
    for (int i = 0; i < 6; i++) {
        int px = ((i * 37 + 11 - off) % 128 + 128) % 128;
        g.drawPixel(px, 61 + (i % 2));
    }
    for (uint8_t i = 0; i < game.obstacle_count(); i++) {
        const Game::Obstacle& o = game.obstacle(i);
        int x = (int)o.x;
        if (o.kind == Game::Kind::Erro) {
            draw_erro(g, x);
        } else {
            for (int k = 0; k < o.w; k += 8) draw_bug(g, x + k);
        }
    }
    bool over = game.state() == Game::State::Over;
    // parado (antes de começar / perdeu) = pose do chão sem correr
    mascot_run(g, Game::PLAYER_X, GAME_FLOOR - (int)game.height(),
               game.state() == Game::State::Running ? now_ms : 0, !game.on_ground());

    if (game.state() == Game::State::Ready) {
        draw_centered(g, 30, "Clique pra pular!");
        draw_centered(g, 43, "segure: sair");
    } else if (over) {
        g.setDrawColor(0);
        g.drawBox(30, 18, 68, 28);
        g.setDrawColor(1);
        g.drawRFrame(30, 18, 68, 28, 3);
        g.setFont(u8g2_font_7x14B_tf);
        draw_centered(g, 32, game.score() >= best && best > 0 ? "RECORDE!" : "BUG!");
        g.setFont(u8g2_font_6x12_tf);
        draw_centered(g, 43, "de novo?");
    }
}

// Tela inteira quando o PC não responde: bonequinho dormindo + como resolver.
// Descanso: tela cheia com o bonequinho grande dormindo, no meio da tela (sem a hora).
static void draw_asleep(U8G2& g, uint32_t now_ms) {
    // bonequinho (44 px de largura) no meio da tela; anda ±6 px por minuto contra marcas no OLED
    int drift = (int)((now_ms / 60000UL) % 5) * 3 - 6;
    mascot_sleep_big(g, (128 - 44) / 2 + drift, 50, now_ms);
}

static void draw_disconnected(U8G2& g, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(0, 11, "SEM CONEXAO");
    mascot_sleep(g, 4, 59, now_ms);
    g.drawStr(30, 30, "Abra o programa");
    g.drawStr(30, 44, "MiniClaude no PC");
    g.drawStr(30, 58, "icone no relogio");
}

void ui_boot(U8G2& g, uint32_t t_ms) {
    g.clearBuffer();
    g.setFontMode(1);
    // bonequinho cai e quica no meio da parte azul
    mascot_drop(g, 53, 44, t_ms);
    // "MiniClaude" digitado embaixo a partir de 900 ms
    static const char* NAME = "MiniClaude";
    uint8_t n = typed_chars(t_ms, 900, 70, (uint8_t)strlen(NAME));
    if (n) {
        char buf[12];
        memcpy(buf, NAME, n);
        buf[n] = '\0';
        g.setFont(u8g2_font_7x14B_tf);
        g.drawStr((128 - g.getStrWidth(NAME)) / 2, 61, buf);
    }
    // barrinha de carregamento na faixa amarela
    int w = t_ms >= BOOT_MS ? 124 : (int)(124 * t_ms / BOOT_MS);
    g.drawFrame(1, 4, 126, 8);
    g.drawBox(2, 5, w, 6);
    g.sendBuffer();
}

void ui_claude_screen(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, uint8_t screen,
                      int dx) {
    switch (screen) {
        case SCREEN_SESSOES:
            ui_status(g, s, now_ms, muted, "SESSOES");
            draw_sessions(g, s, dx, now_ms);
            break;
        case SCREEN_AGORA:
            ui_status(g, s, now_ms, muted, "AGORA");
            draw_agora(g, s, dx, now_ms);
            break;
        case SCREEN_RITMO:
            ui_status(g, s, now_ms, muted, "RITMO");
            draw_ritmo(g, s, dx, now_ms);
            break;
        default:
            ui_status(g, s, now_ms, muted, "USO");
            draw_usage(g, s, dx);
    }
}

void ui_alert(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted) {
    draw_alert(g, s, now_ms, muted, false);
}

void ui_asleep(U8G2& g, const DeviceState& s, uint32_t now_ms) {
    draw_asleep(g, now_ms);
    if (!(s.apps_on & APP_BIT_WEATHER) || !weather_active(s.wx, now_ms)) return;
    // tempo à esquerda do bonequinho (os "Z" sobem pela direita), andando junto com ele
    // contra marcas no OLED
    int drift = (int)((now_ms / 60000UL) % 5) * 3 - 6;
    int x = 10 + drift / 2;
    weather_icon_small(g, x + 2, 26, s.wx.icon, s.wx.day);
    g.setFont(u8g2_font_6x10_tf);
    weather_draw_temp(g, x, 50, s.wx.temp);
}

void ui_disconnected(U8G2& g, uint32_t now_ms) { draw_disconnected(g, now_ms); }

void ui_settings(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const Settings& cfg,
                 const SettingsMenu& menu) {
    ui_status(g, s, now_ms, muted,
              menu.page() == SettingsMenu::Page::Extras ? "EXTRAS" : "CONFIGURACOES");
    draw_menu(g, cfg, menu, s, now_ms);
}

void ui_prefs(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, const char* title,
              const PrefsMenu& m) {
    ui_status(g, s, now_ms, muted, title);
    const uint8_t ROWS = 3;
    const uint8_t count = m.item_count();
    uint8_t first = list_first_visible(m.cursor(), count, ROWS);
    float target = 18 + (m.cursor() - first) * 15;
    shown_cursor_y = approach(shown_cursor_y, target, 0.4f);
    g.setFont(u8g2_font_6x12_tf);
    g.drawBox(0, (int)shown_cursor_y, 126, 14);
    for (uint8_t r = 0; r < ROWS && first + r < count; r++) {
        uint8_t id = first + r;
        int y = 29 + r * 15;
        bool sel = id == m.cursor();
        g.setDrawColor(2);  // XOR: texto escuro em cima da faixa, claro fora dela
        g.drawStr(3, y, m.item_label(id));
        const char* val = m.item_value(id);
        if (val) {
            int w = g.getStrWidth(val);
            int x = 123 - w;
            if (sel && m.editing()) {
                x -= 6;
                if ((now_ms / 300) % 2 == 0) {  // setinhas piscando: "dá pra mudar"
                    g.drawTriangle(x - 6, y - 4, x - 2, y - 7, x - 2, y - 1);
                    g.drawTriangle(x + w + 6, y - 4, x + w + 2, y - 7, x + w + 2, y - 1);
                }
            }
            g.drawStr(x, y, val);
        }
        g.setDrawColor(1);
    }
    if (count > ROWS) {
        int h = 46 * ROWS / count;
        g.drawBox(127, 17 + 46 * first / count, 1, h);
    }
}

void ui_hold_hint(U8G2& g, uint32_t held_ms) {
    if (held_ms <= Button::LONG_MS) return;
    uint32_t span = Button::VERY_LONG_MS - Button::LONG_MS;
    uint32_t t = held_ms - Button::LONG_MS;
    if (t > span) t = span;
    g.setDrawColor(0);
    g.drawBox(0, 50, 128, 14);
    g.setDrawColor(1);
    g.drawFrame(0, 50, 128, 14);
    g.drawBox(1, 51, (int)(126 * t / span), 12);
    g.setDrawColor(2);
    g.setFont(u8g2_font_6x12_tf);
    const char* txt = "segure: ajustes";
    g.drawStr((128 - g.getStrWidth(txt)) / 2, 61, txt);
    g.setDrawColor(1);
}

void ui_game(U8G2& g, const Game& game, uint32_t best, uint32_t now_ms) {
    draw_game(g, game, best, now_ms);
}

// ---------- pedido de permissão ----------

void ui_permission(U8G2& g, const DeviceState& s, uint32_t now_ms) {
    const DeviceState::Perm& p = s.perm;
    // faixa de cima: a pergunta ("Rodar este comando?"), piscando o fundo de leve
    g.setFont(u8g2_font_6x10_tf);
    bool inv = (now_ms / 600) % 2 == 0;
    if (inv) g.drawBox(0, 0, 128, 14);
    g.setDrawColor(inv ? 0 : 1);
    g.drawStr((128 - g.getStrWidth(p.q)) / 2, 11, p.q);
    g.setDrawColor(1);
    // parte grande: o detalhe em até 4 linhas, quebrando nas palavras
    g.setFont(u8g2_font_5x8_tf);
    const int COLS = 25;
    const char* t = p.txt;
    char line[COLS + 1];
    for (int row = 0; row < 4 && *t; row++) {
        int n = (int)strlen(t);
        if (n > COLS) {
            n = COLS;
            for (int k = COLS; k > COLS / 2; k--)  // corta no último espaço da linha
                if (t[k] == ' ') { n = k; break; }
        }
        memcpy(line, t, n);
        line[n] = '\0';
        g.drawStr(2, 24 + row * 9, line);
        t += n;
        while (*t == ' ') t++;
    }
    // tempo que falta (barra encolhendo) e o que o botão faz
    uint32_t total = p.secs * 1000u, el = now_ms - p.start_ms;
    int w = el >= total ? 0 : (int)((total - el) * 126 / total);
    g.drawBox(1, 55, w, 1);
    g.drawStr(1, 63, "1x SIM  segure NAO  2x PC");
}

// ---------- pergunta de múltipla escolha ----------

void ui_ask(U8G2& g, const DeviceState& s, uint32_t now_ms) {
    const DeviceState::Ask& q = s.ask;
    // faixa de cima: título e "1/2"
    g.drawBox(0, 0, 128, 14);
    g.setDrawColor(0);
    g.setFont(u8g2_font_6x10_tf);
    g.drawStr(2, 11, q.h[0] ? q.h : "Pergunta");
    if (q.n > 1) {
        char k[8];
        snprintf(k, sizeof k, "%u/%u", (unsigned)q.i, (unsigned)q.n);
        g.drawStr(126 - g.getStrWidth(k), 11, k);
    }
    g.setDrawColor(1);
    // a pergunta em até 2 linhas
    g.setFont(u8g2_font_5x8_tf);
    const int COLS = 25;
    const char* t = q.q;
    char line[COLS + 1];
    for (int row = 0; row < 2 && *t; row++) {
        int n = (int)strlen(t);
        if (n > COLS) {
            n = COLS;
            for (int k = COLS; k > COLS / 2; k--)
                if (t[k] == ' ') { n = k; break; }
        }
        memcpy(line, t, n);
        line[n] = '\0';
        g.drawStr(2, 23 + row * 9, line);
        t += n;
        while (*t == ' ') t++;
    }
    // item do cursor, grande, com setinhas e caixinha de marcar (várias)
    const char* label = q.on_pc() ? "Responder no PC" : q.on_confirm() ? "Confirmar" : q.opts[q.cursor];
    g.drawRFrame(0, 33, 128, 17, 3);
    g.setFont(u8g2_font_7x14B_tf);
    if (g.getStrWidth(label) > 104) g.setFont(u8g2_font_6x10_tf);
    int x = (128 - g.getStrWidth(label)) / 2;
    if (q.multi && q.cursor < q.nopt) {
        x += 6;
        if ((q.marked >> q.cursor) & 1) g.drawBox(x - 12, 37, 8, 8);
        else g.drawFrame(x - 12, 37, 8, 8);
    }
    g.drawStr(x, 46, label);
    // bolinhas: em qual item está
    uint8_t n = q.items();
    int x0 = 64 - n * 4;
    for (uint8_t i = 0; i < n; i++) {
        if (i == q.cursor) g.drawBox(x0 + i * 8, 52, 4, 3);
        else g.drawFrame(x0 + i * 8, 52, 4, 3);
    }
    g.setFont(u8g2_font_5x8_tf);
    g.drawStr(1, 63, q.multi && q.cursor < q.nopt ? "clique: outra  segure: marca"
                                                    : "clique: outra  segure: escolhe");
}

// ---------- instalar o programa do PC ----------

void ui_install(U8G2& g, uint32_t now_ms) {
    // QR code com 2 px por módulo, em fundo aceso com margem (o celular lê escuro no claro)
    const int S = 2, X = 1, Y = 1, N = INSTALL_QR_SIZE;
    g.drawBox(X, Y, N * S + 4, N * S + 4);
    g.setDrawColor(0);
    for (int y = 0; y < N; y++)
        for (int x = 0; x < N; x++)
            if (INSTALL_QR[y * INSTALL_QR_ROW_BYTES + x / 8] & (0x80 >> (x % 8)))
                g.drawBox(X + 2 + x * S, Y + 2 + y * S, S, S);
    g.setDrawColor(1);
    // texto à direita
    int tx = X + N * S + 8;
    g.setFont(u8g2_font_6x10_tf);
    g.drawStr(tx, 10, "Instale o");
    g.drawStr(tx, 20, "MiniClaude");
    g.drawStr(tx, 30, "no PC:");
    g.setFont(u8g2_font_5x8_tf);
    bool blink = (now_ms / 700) % 2;
    g.drawStr(tx, 42, blink ? "aponte a" : "ou abra");
    g.drawStr(tx, 51, blink ? "camera" : "arthur-fuhr");
    g.drawStr(tx, 60, blink ? "no QR" : ".github.io");
}
