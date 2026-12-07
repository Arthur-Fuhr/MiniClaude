#include "apps.h"

#include <ctype.h>
#include <stdio.h>

#include "settings_store.h"
#include "discord.h"
#include "monitor.h"
#include "teams.h"
#include "weather.h"
#include "home.h"
#include "ui.h"

// Ordem do menu (o primeiro aparece ao ligar).
const App* const APPS[] = {&APP_CLAUDE, &APP_CS2, &APP_MUSIC, &APP_DISCORD, &APP_TEAMS, &APP_WEATHER, &APP_HOME, &APP_MONITOR, &APP_SETTINGS};
const uint8_t APP_BITS[] = {0, APP_BIT_CS2, APP_BIT_MUSIC, APP_BIT_DISCORD, APP_BIT_TEAMS, APP_BIT_WEATHER, APP_BIT_HOME, APP_BIT_MONITOR, 0};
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

// ---------- ajustes do app ----------

static PrefsMenu prefs_menu;
static const App* prefs_app = nullptr;

void app_prefs_open(const App& a, uint32_t now_ms) {
    if (!a.prefs) return;
    prefs_app = &a;
    prefs_menu.open(*a.prefs, now_ms);
}

bool app_prefs_is_open() { return prefs_menu.is_open(); }

void app_prefs_button(ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::VeryLong) return;
    PrefsMenu::Action a = ev == ButtonEvent::Short ? prefs_menu.click(now_ms) : prefs_menu.hold(now_ms);
    if (a == PrefsMenu::Action::Saved && prefs_menu.prefs()) prefs_save(*prefs_menu.prefs());
}

void app_prefs_update(uint32_t now_ms) { prefs_menu.update(now_ms); }

void app_prefs_draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    char title[24];
    snprintf(title, sizeof title, "AJUSTES %s", prefs_app ? prefs_app->name : "");
    for (char* p = title; *p; p++) *p = (char)toupper((unsigned char)*p);
    ui_prefs(g, c.state, now_ms, c.muted, title, prefs_menu);
}

// ---------- menu de apps ----------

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
        bool dot = (&a == &APP_CLAUDE && c.state.current()) ||  // alerta esperando
                   (&a == &APP_TEAMS && teams_active(c.state.tm, now_ms) &&  // chat novo / reunião
                    (c.state.tm.unread > 0 || teams_soon(c.state.tm, now_ms)));
        if (dot) {  // pontinho no ícone
            g.setDrawColor(0);
            g.drawDisc(x + 30, ICON_Y + 1, 5);
            g.setDrawColor(1);
            if ((now_ms / 600) % 2 == 0) g.drawDisc(x + 30, ICON_Y + 1, 3);
            else g.drawCircle(x + 30, ICON_Y + 1, 3);
        }
        g.drawStr(x + 16 - g.getStrWidth(a.name) / 2, 61, a.name);
    }
    if (l.count() > 1) {  // setinhas dos lados: tem mais apps
        for (int i = 0; i < 4; i++) {
            g.drawVLine(3 + i, 33 - i, 2 * i + 1);
            g.drawVLine(124 - i, 33 - i, 2 * i + 1);
        }
    }
}
