#include "ui.h"

#include <math.h>
#include <string.h>
#include <time.h>

#include "anim.h"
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
    int avail = x - 2;
    if (avail <= 0) return;
    int w = g.getStrWidth(title);
    int off = marquee_offset(now_ms, w, avail);
    g.setClipWindow(0, 0, avail, 16);
    g.drawStr(-off, 11, title);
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

// Engrenagem girando devagar (tela CONFIG): aro, furo e 8 dentes.
static void draw_gear(U8G2& g, int cx, int cy, uint32_t now_ms) {
    float a0 = (float)(now_ms % 8000) / 8000.0f * 2.0f * (float)M_PI;  // 1 volta a cada 8 s
    g.drawDisc(cx, cy, 7);
    for (int i = 0; i < 8; i++) {
        float a = a0 + i * (float)M_PI / 4.0f;
        g.drawDisc(cx + (int)lroundf(8.5f * cosf(a)), cy + (int)lroundf(8.5f * sinf(a)), 2);
    }
    g.setDrawColor(0);
    g.drawDisc(cx, cy, 3);
    g.setDrawColor(1);
}

// Tela CONFIG no ciclo (menu fechado): resumo das opções e como abrir.
static void draw_config(U8G2& g, int dx, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(dx, 38, "Segure o botao");
    g.drawStr(dx, 52, "para abrir");
    draw_gear(g, dx + 110, 40, now_ms);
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
// Descanso: tela cheia com o bonequinho grande dormindo; só a hora pequena em cima.
static void draw_asleep(U8G2& g, const DeviceState& s, uint32_t now_ms) {
    char clk[8];
    clock_text(s, now_ms, clk, sizeof clk);
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(128 - g.getStrWidth(clk), 11, clk);
    int drift = (now_ms / 60000UL) % 5;  // anda devagar contra marcas no OLED
    mascot_sleep_big(g, 24 + drift * 3, 63, now_ms);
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

void ui_draw(U8G2& g, const DeviceState& s, uint32_t now_ms, bool muted, uint8_t screen,
             uint32_t slide_start_ms, bool asleep, const Settings& cfg, const SettingsMenu& menu,
             const Game* game, uint32_t best) {
    g.clearBuffer();
    g.setFontMode(1);
    muted = muted || !cfg.sound_on();  // alto-falante com X também quando o volume está desligado
    if (game) {
        draw_game(g, *game, best, now_ms);
    } else if (menu.is_open()) {
        draw_status(g, s, now_ms, muted,
                    menu.page() == SettingsMenu::Page::Extras ? "EXTRAS" : "CONFIGURACOES");
        draw_menu(g, cfg, menu, s, now_ms);
    } else if (!pc_connected(s, now_ms)) {
        draw_disconnected(g, now_ms);
    } else if (s.current()) {
        draw_alert(g, s, now_ms, muted, false);
    } else if (asleep) {
        draw_asleep(g, s, now_ms);
    } else {
        int dx = (now_ms / 60000UL) % 3;  // anda 0..2 px por minuto, contra marcas na tela
        dx += slide_offset(now_ms, slide_start_ms, 150);  // tela nova entra deslizando
        switch (screen) {
            case SCREEN_SESSOES:
                draw_status(g, s, now_ms, muted, "SESSOES");
                draw_sessions(g, s, dx, now_ms);
                break;
            case SCREEN_AGORA:
                draw_status(g, s, now_ms, muted, "AGORA");
                draw_agora(g, s, dx, now_ms);
                break;
            case SCREEN_RITMO:
                draw_status(g, s, now_ms, muted, "RITMO");
                draw_ritmo(g, s, dx, now_ms);
                break;
            case SCREEN_CONFIG:
                draw_status(g, s, now_ms, muted, "CONFIGURACOES");
                draw_config(g, dx, now_ms);
                break;
            default:
                draw_status(g, s, now_ms, muted, "USO");
                draw_usage(g, s, dx);
        }
    }
    g.sendBuffer();
}
