// App "Clima" (opcional, instalado pela janela Apps do PC): tempo agora, máxima/mínima, chance
// de chuva e as próximas horas. Os dados vêm do Open-Meteo pelo PC (plugins/weather.py).
// Botão: segurar = volta pro menu.
#include <Arduino.h>
#include <stdio.h>

#include "anim.h"
#include "apps.h"
#include "ui.h"
#include "weather.h"
#include "weather_draw.h"

static void icon(U8G2& g, int x, int y, uint32_t now_ms) { weather_icon_big(g, x, y, 'P', true, now_ms); }

static void open(AppContext&, uint32_t) {}

static AppResult button(AppContext&, ButtonEvent ev, uint32_t) {
    return ev == ButtonEvent::Long ? AppResult::Exit : AppResult::Stay;
}

static void center(U8G2& g, const char* s, int y) { g.drawStr((128 - g.getStrWidth(s)) / 2, y, s); }

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const Weather& w = c.state.wx;
    if (!weather_active(w, now_ms)) {
        ui_status(g, c.state, now_ms, c.muted, "Clima");
        g.setFont(u8g2_font_7x14B_tf);
        center(g, pc_connected(c.state, now_ms) ? "BUSCANDO..." : "SEM O PC", 36);
        g.setFont(u8g2_font_6x12_tf);
        center(g, pc_connected(c.state, now_ms) ? "o tempo da cidade" : "Abra o MiniClaude", 52);
        return;
    }
    ui_status(g, c.state, now_ms, c.muted, w.city[0] ? w.city : "Clima");
    // ícone grande à esquerda, temperatura grande ao lado
    weather_icon_big(g, 0, 16, w.icon, w.day, now_ms);
    g.setFont(u8g2_font_logisoso16_tn);
    weather_draw_temp(g, 36, 34, w.temp);
    g.setFont(u8g2_font_5x8_tf);
    g.drawStr(36, 43, weather_name(w.icon));
    // máx/mín e chuva à direita
    char buf[16];
    if (w.has_hilo) {
        snprintf(buf, sizeof buf, "%d/%d", w.hi, w.lo);
        int x = 127 - g.getStrWidth(buf) - 3;
        g.drawStr(x, 24, buf);
        g.drawCircle(126, 18, 1);
    }
    if (w.rain >= 0) {
        snprintf(buf, sizeof buf, "chuva %d%%", w.rain);
        g.drawStr(127 - g.getStrWidth(buf), 34, buf);
    }
    snprintf(buf, sizeof buf, "sens %d", w.feels);
    g.drawStr(127 - g.getStrWidth(buf) - 3, 43, buf);
    g.drawCircle(126, 37, 1);
    // próximas horas: "17h" ícone temperatura
    g.drawHLine(0, 46, 128);
    for (uint8_t i = 0; i < w.nhours; i++) {
        int x = i * 32;
        snprintf(buf, sizeof buf, "%uh", (unsigned)w.hours[i].hour);
        g.drawStr(x + 1, 55, buf);
        weather_icon_small(g, x + 18, 47, w.hours[i].icon, w.hours[i].hour >= 6 && w.hours[i].hour < 19);
        weather_draw_temp(g, x + 8, 64, w.hours[i].temp);
    }
}

const App APP_WEATHER = {"Clima", icon, open, button, nullptr, draw, nullptr, nullptr, nullptr};
