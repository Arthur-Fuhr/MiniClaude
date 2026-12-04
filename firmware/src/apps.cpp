#include "apps.h"

#include "discord.h"
#include "ui.h"

// Ordem do menu (o primeiro aparece ao ligar).
const App* const APPS[] = {&APP_CLAUDE, &APP_CS2, &APP_DISCORD, &APP_SETTINGS};
const uint8_t APP_BITS[] = {0, APP_BIT_CS2, APP_BIT_DISCORD, 0};
const uint8_t APP_COUNT = sizeof(APPS) / sizeof(APPS[0]);
static_assert(sizeof(APP_BITS) == sizeof(APPS) / sizeof(APPS[0]), "um bit por app");
static_assert(sizeof(APPS) / sizeof(APPS[0]) <= MAX_APPS, "aumente MAX_APPS");

static uint8_t visible[MAX_APPS];
static uint8_t nvisible = 0;
static int16_t visible_mask = -1;  // -1 = ainda não calculou

bool apps_visible_update(uint8_t on_mask) {
    if (visible_mask == on_mask) return false;
    visible_mask = on_mask;
    nvisible = visible_apps(APP_BITS, APP_COUNT, on_mask, visible);
    return true;
}

uint8_t apps_visible_count() { return nvisible; }

const App& app_at(uint8_t pos) { return *APPS[visible[pos < nvisible ? pos : 0]]; }

int apps_visible_pos(const App* a) {
    for (uint8_t i = 0; i < nvisible; i++) {
        if (APPS[visible[i]] == a) return i;
    }
    return -1;
}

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
        const App& a = app_at(i);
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
