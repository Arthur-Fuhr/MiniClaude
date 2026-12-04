#include "apps.h"

#include "ui.h"

// Ordem do menu (o primeiro aparece ao ligar).
const App* const APPS[] = {&APP_CLAUDE, &APP_SETTINGS};
const uint8_t APP_COUNT = sizeof(APPS) / sizeof(APPS[0]);

static const int ICON_X = 48, ICON_Y = 18;  // ícone 32x32 no meio da parte azul

void launcher_draw(U8G2& g, AppContext& c, const AppLauncher& l, uint32_t now_ms) {
    // bolinhas na faixa amarela: em qual app está (cheia = o da frente)
    for (uint8_t i = 0; i < l.count(); i++) {
        int x = 1 + i * 8;
        if (i == l.current()) g.drawBox(x, 5, 5, 5);
        else g.drawFrame(x, 5, 5, 5);
    }
    ui_status(g, c.state, now_ms, c.muted, "", 1 + l.count() * 8);

    int drift = (now_ms / 60000UL) % 3 - 1;  // anda 1 px por minuto, contra marcas na tela
    g.setFont(u8g2_font_6x12_tf);
    for (uint8_t i = 0; i < l.count(); i++) {
        int x;
        if (!l.icon_x(i, now_ms, ICON_X + drift, x)) continue;
        const App& a = *APPS[i];
        a.icon(g, x, ICON_Y, now_ms);
        g.drawStr(x + 16 - g.getStrWidth(a.name) / 2, 61, a.name);
    }
    if (l.count() > 1) {  // setinhas dos lados: tem mais apps
        for (int i = 0; i < 4; i++) {
            g.drawVLine(3 + i, 33 - i, 2 * i + 1);
            g.drawVLine(124 - i, 33 - i, 2 * i + 1);
        }
    }
}
