// App "Claude": uso e limites, sessões, o que está fazendo agora e ritmo.
// Clique = próxima tela; segurar = volta pro menu. Sem PC: tela "sem conexão".
#include "anim.h"
#include "apps.h"
#include "ui.h"

static uint8_t screen = SCREEN_USO;
static uint32_t slide_start = 0;  // quando a tela mudou (entra deslizando da direita)

// Ícone: quadrado arredondado com o bonequinho vazado, piscando de vez em quando.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawRBox(x, y, 32, 32, 6);
    g.setDrawColor(0);
    int bx = x + 7, by = y + 8;
    g.drawBox(bx, by, 18, 12);                                   // corpo
    for (int i = 0; i < 4; i++) g.drawBox(bx + 2 + i * 4, by + 12, 2, 4);  // perninhas
    g.drawBox(bx - 2, by + 3, 2, 4);                             // bracinhos
    g.drawBox(bx + 18, by + 3, 2, 4);
    g.setDrawColor(1);
    if (now_ms % 4000 < 150) {  // piscando
        g.drawBox(bx + 4, by + 4, 3, 1);
        g.drawBox(bx + 11, by + 4, 3, 1);
    } else {
        g.drawBox(bx + 4, by + 3, 2, 3);
        g.drawBox(bx + 12, by + 3, 2, 3);
    }
}

static void open(AppContext&, uint32_t now_ms) {
    screen = SCREEN_USO;
    slide_start = now_ms;
}

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::Long) return AppResult::Exit;
    if (pc_connected(c.state, now_ms)) {
        screen = (screen + 1) % SCREEN_COUNT;  // Uso → Sessões → Agora → Ritmo
        slide_start = now_ms;
    }
    return AppResult::Stay;
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    if (!pc_connected(c.state, now_ms)) {
        ui_disconnected(g, now_ms);
        return;
    }
    int dx = (now_ms / 60000UL) % 3;  // anda 0..2 px por minuto, contra marcas na tela
    dx += slide_offset(now_ms, slide_start, 150);
    ui_claude_screen(g, c.state, now_ms, c.muted, screen, dx);
}

const App APP_CLAUDE = {"Claude", icon, open, button, nullptr, draw, nullptr, nullptr, &PREFS_CLAUDE};
