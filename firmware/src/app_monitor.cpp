// App "Monitor" (opcional, instalado pela janela Apps do PC): uso de CPU, GPU e RAM e
// temperaturas, pra deixar do lado jogando ou compilando.
// Clique = próxima tela (resumo → gráfico 60 s → GPU); segurar = volta pro menu.
// Aberto, a tela não dorme e o app avisa o PC a cada 4 s (o PC só lê com o app aberto).
// Temperatura alta: o número fica piscando invertido e o título avisa. Sem bip.
#include <Arduino.h>
#include <stdio.h>

#include "anim.h"
#include "apps.h"
#include "monitor.h"
#include "ui.h"

enum : uint8_t { MS_SUMMARY = 0, MS_GRAPH, MS_GPU };

static uint8_t screen = MS_SUMMARY;
static uint32_t slide_start = 0;
static uint32_t opened_ms = 0;
static MonPing ping;

// Valores mostrados andam até o real (barras enchendo, números contando).
static float sh_cpu = 0, sh_gpu = 0, sh_ram = 0, sh_gpu2 = 0;

static void tell_pc(bool on) {
    Serial.println(on ? "{\"t\":\"mon\",\"on\":1}" : "{\"t\":\"mon\",\"on\":0}");
}

// Ícone: monitorzinho com um gráfico subindo e descendo dentro.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawRFrame(x + 1, y + 3, 30, 21, 2);
    g.drawBox(x + 13, y + 24, 6, 3);   // pé
    g.drawBox(x + 9, y + 27, 14, 2);   // base
    static const uint8_t wave[] = {12, 10, 13, 8, 9, 5, 7, 11, 6, 9, 4, 8, 10, 7};
    const int n = sizeof wave;
    uint32_t shift = now_ms / 250;
    int px = 0, py = 0;
    for (int i = 0; i < 13; i++) {
        int cx = x + 4 + i * 2;
        int cy = y + 6 + wave[(i + shift) % n];
        if (i) g.drawLine(px, py, cx, cy);
        px = cx;
        py = cy;
    }
}

static void open(AppContext&, uint32_t now_ms) {
    screen = MS_SUMMARY;
    slide_start = now_ms;
    opened_ms = now_ms;
    sh_cpu = sh_gpu = sh_ram = sh_gpu2 = 0;  // barras enchem do zero ao abrir
    ping.reset();
    if (ping.due(now_ms)) tell_pc(true);
}

static uint8_t screen_count(const PcMon& m) { return m.gpu >= 0 || m.gpu_t >= 0 ? 3 : 2; }

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (ev == ButtonEvent::Long) {
        tell_pc(false);
        return AppResult::Exit;
    }
    if (mon_active(c.state.mon, now_ms)) {
        screen = (uint8_t)((screen + 1) % screen_count(c.state.mon));
        slide_start = now_ms;
    }
    return AppResult::Stay;
}

static AppResult update(AppContext&, uint32_t now_ms) {
    if (ping.due(now_ms)) tell_pc(true);
    return AppResult::Stay;
}

static bool awake(const AppContext&, uint32_t) { return true; }  // aberto: nunca dorme

static float anim(float shown, int16_t target) {
    return target < 0 ? 0 : approach(shown, (float)target, 0.2f);
}

static void draw_waiting(U8G2& g, AppContext& c, uint32_t now_ms) {
    ui_status(g, c.state, now_ms, c.muted, "Monitor");
    g.setFont(u8g2_font_6x12_tf);
    bool pc = pc_connected(c.state, now_ms);
    if (pc && now_ms - opened_ms < 4000) {  // acabou de abrir: o PC responde em ~1 s
        char t[16];
        snprintf(t, sizeof t, "lendo o PC %c", spinner_char(now_ms));
        g.drawStr((128 - g.getStrWidth(t)) / 2, 42, t);
        return;
    }
    const char* l1 = pc ? "O PC nao respondeu:" : "Abra o MiniClaude";
    const char* l2 = pc ? "reabra o MiniClaude" : "no PC";
    g.setFont(u8g2_font_7x14B_tf);
    g.drawStr((128 - g.getStrWidth("SEM DADOS")) / 2, 33, "SEM DADOS");
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr((128 - g.getStrWidth(l1)) / 2, 48, l1);
    g.drawStr((128 - g.getStrWidth(l2)) / 2, 61, l2);
}

// Temperatura no canto: "64°" ou "--". Quente = invertida piscando devagar.
static void draw_temp(U8G2& g, int right_x, int y, int16_t t, bool hot, uint32_t now_ms) {
    char buf[8];
    if (t < 0) snprintf(buf, sizeof buf, "--");
    else snprintf(buf, sizeof buf, "%d\xb0", t);
    int w = g.getStrWidth(buf);
    int x = right_x - w;
    if (hot && (now_ms / 600) % 2 == 0) {
        g.drawBox(x - 1, y - 10, w + 2, 12);
        g.setDrawColor(0);
        g.drawStr(x, y, buf);
        g.setDrawColor(1);
    } else {
        g.drawStr(x, y, buf);
    }
}

// Linha do resumo: "CPU [barra] 38%  64°"
static void draw_row(U8G2& g, int dx, int y, const char* label, int16_t pct, float shown) {
    g.drawStr(dx, y, label);
    const int bx = dx + 21, bw = 50;
    g.drawFrame(bx, y - 8, bw, 8);
    if (pct >= 0 && shown > 0.5f) {
        int w = (int)((shown > 100 ? 100 : shown) * (bw - 2) / 100);
        g.drawBox(bx + 1, y - 7, w, 6);
    }
    char buf[8];
    if (pct < 0) snprintf(buf, sizeof buf, "--%%");
    else snprintf(buf, sizeof buf, "%d%%", (int)(shown + 0.5f));
    g.drawStr(dx + 98 - g.getStrWidth(buf), y, buf);
}

static const char* hot_title(const PcMon& m) {
    bool ch = mon_cpu_hot(m), gh = mon_gpu_hot(m);
    return ch && gh ? "CPU+GPU QUENTES" : ch ? "CPU QUENTE" : gh ? "GPU QUENTE" : nullptr;
}

static void draw_summary(U8G2& g, const PcMon& m, int dx, uint32_t now_ms) {
    g.setFont(u8g2_font_6x12_tf);
    draw_row(g, dx, 29, "CPU", m.cpu, sh_cpu);
    draw_temp(g, dx + 127, 29, m.cpu_t, mon_cpu_hot(m), now_ms);
    draw_row(g, dx, 44, "GPU", m.gpu, sh_gpu);
    draw_temp(g, dx + 127, 44, m.gpu_t, mon_gpu_hot(m), now_ms);
    draw_row(g, dx, 59, "RAM", m.ram, sh_ram);
    char buf[8];
    if (m.ram_used10 >= 0) snprintf(buf, sizeof buf, "%dG", (m.ram_used10 + 5) / 10);
    else snprintf(buf, sizeof buf, "--");
    g.drawStr(dx + 127 - g.getStrWidth(buf), 59, buf);
}

// Gráfico dos últimos ~60 s: CPU linha cheia, GPU pontilhada. Legenda na faixa amarela.
static void draw_graph(U8G2& g, const PcMon& m, int dx) {
    const int top = 18, bottom = 63, h = bottom - top;
    const int left = dx + 2, step = 2;  // 60 amostras x 2 px = 120 px
    for (int y = top; y <= bottom; y += h / 2)
        for (int x = left; x < left + 120; x += 4) g.drawPixel(x, y);  // grade 0/50/100%
    int first = PcMon::HIST - m.hist_n;  // começa encostado à direita
    for (int pass = 0; pass < 2; pass++) {
        bool gpu = pass == 1;
        int px = -1, py = -1;
        for (uint8_t i = 0; i < m.hist_n; i++) {
            uint8_t v = m.hist(gpu, i);
            if (v == PcMon::NONE) { px = -1; continue; }
            int x = left + (first + i) * step;
            int y = bottom - v * h / 100;
            if (!gpu) {
                if (px >= 0) g.drawLine(px, py, x, y);
                else g.drawPixel(x, y);
            } else if (i % 2 == 0) {  // pontilhada
                g.drawBox(x, y, 2, 2);
            }
            px = x;
            py = y;
        }
    }
}

static void draw_graph_legend(U8G2& g, const PcMon& m) {
    g.setFont(u8g2_font_5x8_tf);
    char buf[12];
    snprintf(buf, sizeof buf, "CPU %d", m.cpu < 0 ? 0 : m.cpu);
    g.drawStr(0, 10, buf);
    int x = g.getStrWidth(buf) + 2;
    g.drawHLine(x, 7, 7);
    x += 12;
    if (m.gpu >= 0) {
        snprintf(buf, sizeof buf, "GPU %d", m.gpu);
        g.drawStr(x, 10, buf);
        x += g.getStrWidth(buf) + 2;
        for (int i = 0; i < 7; i += 3) g.drawBox(x + i, 6, 2, 2);
    }
}

static void draw_gpu(U8G2& g, const PcMon& m, int dx, uint32_t now_ms) {
    char buf[16];
    // uso grande à esquerda
    g.setFont(u8g2_font_logisoso22_tn);
    snprintf(buf, sizeof buf, "%d", m.gpu < 0 ? 0 : (int)(sh_gpu2 + 0.5f));
    g.drawStr(dx + 2, 46, m.gpu < 0 ? "--" : buf);
    int w = g.getStrWidth(m.gpu < 0 ? "--" : buf);
    g.setFont(u8g2_font_6x12_tf);
    g.drawStr(dx + 4 + w, 46, "%");

    // coluna da direita: temperatura, consumo, clock
    draw_temp(g, dx + 127, 28, m.gpu_t, mon_gpu_hot(m), now_ms);
    if (m.gpu_w >= 0) snprintf(buf, sizeof buf, "%dW", m.gpu_w);
    else snprintf(buf, sizeof buf, "--W");
    g.drawStr(dx + 127 - g.getStrWidth(buf), 40, buf);
    if (m.gpu_mhz >= 0) snprintf(buf, sizeof buf, "%dMHz", m.gpu_mhz);
    else snprintf(buf, sizeof buf, "--MHz");
    g.drawStr(dx + 127 - g.getStrWidth(buf), 52, buf);
    if (m.gpu_fan >= 0) {
        snprintf(buf, sizeof buf, "fan %d%%", m.gpu_fan);
        g.setFont(u8g2_font_5x8_tf);
        g.drawStr(dx + 2, 54, buf);
        g.setFont(u8g2_font_6x12_tf);
    }

    // VRAM embaixo: barra + "5.3/12G"
    if (m.vram_total > 0 && m.vram_used >= 0) {
        int used10 = (int)((m.vram_used * 10 + 512) / 1024);
        int total = (int)((m.vram_total + 512) / 1024);
        snprintf(buf, sizeof buf, "%d.%d/%dG", used10 / 10, used10 % 10, total);
        int tw = g.getStrWidth(buf);
        g.setFont(u8g2_font_5x8_tf);
        g.drawStr(dx, 63, "VRAM");
        g.setFont(u8g2_font_6x12_tf);
        int bx = dx + 22, bw = 128 - 22 - tw - 3;
        g.drawFrame(bx, 57, bw, 6);
        int fill = (int)((int64_t)m.vram_used * (bw - 2) / m.vram_total);
        if (fill > 0) g.drawBox(bx + 1, 58, fill > bw - 2 ? bw - 2 : fill, 4);
        g.drawStr(dx + 128 - tw, 63, buf);
    }
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    const PcMon& m = c.state.mon;
    if (!mon_active(m, now_ms)) {
        draw_waiting(g, c, now_ms);
        return;
    }
    if (screen >= screen_count(m)) screen = MS_SUMMARY;
    sh_cpu = anim(sh_cpu, m.cpu);
    sh_gpu = anim(sh_gpu, m.gpu);
    sh_ram = anim(sh_ram, m.ram);
    sh_gpu2 = anim(sh_gpu2, m.gpu);

    const char* warn = hot_title(m);
    if (screen == MS_GRAPH) {
        ui_status(g, c.state, now_ms, c.muted, "", 0);
        draw_graph_legend(g, m);  // a hora continua à direita
    } else {
        const char* title = screen == MS_GPU ? (m.gpu_name[0] ? m.gpu_name : "GPU") : "Monitor";
        ui_status(g, c.state, now_ms, c.muted, warn ? warn : title);
    }

    int dx = slide_offset(now_ms, slide_start, 150);
    g.setClipWindow(0, 16, 128, 64);
    if (screen == MS_SUMMARY) draw_summary(g, m, dx, now_ms);
    else if (screen == MS_GRAPH) draw_graph(g, m, dx);
    else draw_gpu(g, m, dx, now_ms);
    g.setMaxClipWindow();
}

const App APP_MONITOR = {"Monitor", icon, open, button, update, draw, nullptr, awake};
