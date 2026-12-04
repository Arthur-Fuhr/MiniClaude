#include "mascot.h"

static const uint32_t CYCLE_MS = 800;
static const uint32_t CROUCH_MS = 120;
static const int JUMP_PX = 9;

// Desenha "buracos" (olhos, boca) no corpo e volta para a cor normal.
static void hole(U8G2& g, int x, int y, int w, int h) {
    g.setDrawColor(0);
    g.drawBox(x, y, w, h);
    g.setDrawColor(1);
}

static void draw_crouch(U8G2& g, int x, int y_base) {
    // corpo achatado e um pouco mais largo: 20x10
    int top = y_base - 11;
    g.drawBox(x + 1, top, 20, 10);
    // bracinhos para baixo, encostados no corpo
    g.drawBox(x - 1, top + 4, 2, 3);
    g.drawBox(x + 21, top + 4, 2, 3);
    // pernas encolhidas (2 px)
    for (int i = 0; i < 4; i++) g.drawBox(x + 4 + i * 4, y_base - 1, 2, 2);
    // olhos fechados (tracinho) de quem fez força
    hole(g, x + 6, top + 4, 3, 1);
    hole(g, x + 13, top + 4, 3, 1);
}

static void draw_air(U8G2& g, int x, int foot_y) {
    // corpo 18x12, pernas 4 px: 16 px de altura no total
    int top = foot_y - 15;
    g.drawBox(x + 2, top, 18, 12);
    // bracinhos levantados
    g.drawBox(x, top - 2, 2, 5);
    g.drawBox(x + 20, top - 2, 2, 5);
    // perninhas
    for (int i = 0; i < 4; i++) g.drawBox(x + 4 + i * 4, foot_y - 3, 2, 4);
    // olhos abertos
    hole(g, x + 6, top + 3, 2, 3);
    hole(g, x + 14, top + 3, 2, 3);
    // sorrisinho
    hole(g, x + 9, top + 8, 4, 1);
    hole(g, x + 8, top + 7, 1, 1);
    hole(g, x + 13, top + 7, 1, 1);
}

void mascot_draw(U8G2& g, int x, int y_base, uint32_t now_ms) {
    uint32_t p = now_ms % CYCLE_MS;
    int jump = 0;
    if (p < CROUCH_MS) {
        draw_crouch(g, x, y_base);
    } else {
        // parábola: 4*t*(1-t) vai de 0 a 1 e volta a 0
        uint32_t span = CYCLE_MS - CROUCH_MS;
        uint32_t t = p - CROUCH_MS;
        jump = (int)(4 * JUMP_PX * t * (span - t) / (span * span));
        draw_air(g, x, y_base - jump);
    }
    // sombra no chão, menor quanto mais alto
    int sw = 18 - jump;
    g.drawHLine(x + 11 - sw / 2, y_base + 2, sw);
}
