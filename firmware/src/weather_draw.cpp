#include "weather_draw.h"

#include <stdio.h>

static void sun(U8G2& g, int cx, int cy, int r, int ray, uint32_t now_ms) {
    g.drawDisc(cx, cy, r);
    int spin = (now_ms / 300) % 2;  // raios piscam alternando
    static const int8_t D[8][2] = {{1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}, {0, -1}, {1, -1}};
    for (int i = spin; i < 8; i += ray > 3 ? 1 : 2) {
        int a = r + 2, b = r + 2 + ray;
        g.drawLine(cx + D[i][0] * a, cy + D[i][1] * a, cx + D[i][0] * b, cy + D[i][1] * b);
    }
}

static void moon(U8G2& g, int cx, int cy, int r) {
    g.drawDisc(cx, cy, r);
    g.setDrawColor(0);
    g.drawDisc(cx + r / 2 + 1, cy - r / 3, r);
    g.setDrawColor(1);
}

// nuvem: três bolas e uma base reta; w = largura
static void cloud(U8G2& g, int x, int y, int w, bool hollow) {
    int r = w / 5;
    if (hollow) {
        g.setDrawColor(0);
        g.drawRBox(x - 1, y + r - 1, w + 2, r * 2 + 2, r);
        g.drawDisc(x + r * 2, y + r, r + 1);
        g.drawDisc(x + r * 3 + r / 2, y + r + r / 2, r);
        g.setDrawColor(1);
    }
    g.drawRBox(x, y + r, w, r * 2, r);
    g.drawDisc(x + r * 2, y + r, r);
    g.drawDisc(x + r * 3 + r / 2, y + r + r / 2, r * 3 / 4 + 1);
}

void weather_icon_big(U8G2& g, int x, int y, char icon, bool day, uint32_t now_ms) {
    uint32_t t = now_ms / 120;
    switch (icon) {
        case 'C':
            if (day) sun(g, x + 16, y + 16, 7, 5, now_ms);
            else moon(g, x + 16, y + 16, 10);
            break;
        case 'P':
            if (day) sun(g, x + 11, y + 10, 5, 3, now_ms);
            else moon(g, x + 11, y + 10, 7);
            cloud(g, x + 6, y + 13, 25, true);
            break;
        case 'N':
            cloud(g, x + 2, y + 4, 22, false);
            cloud(g, x + 8, y + 11, 24, true);
            break;
        case 'F':
            cloud(g, x + 4, y + 2, 24, false);
            for (int i = 0; i < 3; i++) {
                int off = (int)((now_ms / 400 + i) % 3) * 2;
                g.drawHLine(x + 2 + off, y + 22 + i * 4, 26);
            }
            break;
        case 'R':
        case 'T':
        case 'S':
            cloud(g, x + 4, y + 1, 24, false);
            for (int i = 0; i < 4; i++) {  // gotas / flocos caindo
                int dx = x + 7 + i * 6, dy = y + 19 + (int)((t + i * 3) % 10);
                if (icon == 'S') {
                    g.drawPixel(dx, dy);
                    g.drawPixel(dx - 1, dy);
                    g.drawPixel(dx + 1, dy);
                    g.drawPixel(dx, dy - 1);
                    g.drawPixel(dx, dy + 1);
                } else {
                    g.drawLine(dx, dy, dx - 1, dy + 2);
                }
            }
            if (icon == 'T' && (now_ms / 700) % 3 == 0) {  // raio piscando
                g.drawLine(x + 17, y + 15, x + 13, y + 23);
                g.drawLine(x + 13, y + 23, x + 18, y + 23);
                g.drawLine(x + 18, y + 23, x + 14, y + 31);
            }
            break;
        default:
            cloud(g, x + 4, y + 8, 24, false);
    }
}

void weather_icon_small(U8G2& g, int x, int y, char icon, bool day) {
    switch (icon) {
        case 'C':
            if (day) {
                g.drawDisc(x + 6, y + 6, 3);
                g.drawCircle(x + 6, y + 6, 5);
            } else {
                moon(g, x + 6, y + 6, 5);
            }
            break;
        case 'P':
            g.drawCircle(x + 4, y + 4, 3);
            cloud(g, x + 3, y + 4, 10, true);
            break;
        case 'R':
        case 'T':
        case 'S':
            cloud(g, x + 1, y, 11, false);
            for (int i = 0; i < 3; i++) g.drawVLine(x + 3 + i * 3, y + 9, 3);
            break;
        case 'F':
            for (int i = 0; i < 3; i++) g.drawHLine(x + 1, y + 3 + i * 3, 10);
            break;
        default:
            cloud(g, x + 1, y + 2, 11, false);
    }
}

int weather_draw_temp(U8G2& g, int x, int y_base, int temp) {
    char buf[6];
    snprintf(buf, sizeof buf, "%d", temp);
    int w = g.getStrWidth(buf);
    g.drawStr(x, y_base, buf);
    int asc = g.getAscent();
    int r = asc > 12 ? 2 : 1;
    g.drawCircle(x + w + r + 1, y_base - asc + r, r);
    return w + r * 2 + 3;
}
