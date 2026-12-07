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

// ---------- poses novas (animações) ----------

// Corpo em pé de 18x12 com perninhas; olhos abertos ou fechados. Devolve o topo.
static int draw_body(U8G2& g, int x, int y_base, bool eyes_open, int lift) {
    int top = y_base - 15 - lift;
    g.drawBox(x + 2, top, 18, 12);
    for (int i = 0; i < 4; i++) g.drawBox(x + 4 + i * 4, top + 12, 2, 3 + lift);
    if (eyes_open) {
        hole(g, x + 6, top + 3, 2, 3);
        hole(g, x + 14, top + 3, 2, 3);
    } else {
        hole(g, x + 6, top + 4, 3, 1);
        hole(g, x + 13, top + 4, 3, 1);
    }
    return top;
}

void mascot_sleep(U8G2& g, int x, int y_base, uint32_t now_ms) {
    int breathe = (now_ms / 1000) % 2;  // respira: sobe 1 px a cada segundo
    int top = y_base - 15 - breathe;
    g.drawBox(x + 2, top, 18, 12 + breathe);
    for (int i = 0; i < 4; i++) g.drawBox(x + 4 + i * 4, y_base - 3, 2, 3);
    hole(g, x + 6, top + 5, 3, 1);
    hole(g, x + 13, top + 5, 3, 1);
    g.drawBox(x, top + 6, 2, 4);        // bracinhos caídos
    g.drawBox(x + 20, top + 6, 2, 4);
    // três "z" subindo, cada um defasado
    g.setFont(u8g2_font_5x7_tf);
    for (int i = 0; i < 3; i++) {
        uint32_t p = (now_ms + i * 500) % 1500;
        int rise = (int)(p * 12 / 1500);
        int zx = x + 14 + i * 2 + (int)(p / 750);  // sobe em cima da cabeça, até x+24:
                                                   // não atravessa o texto ao lado
        int zy = top - 1 - rise;
        if (zy > 18) g.drawStr(zx, zy, "z");
    }
}

void mascot_wave(U8G2& g, int x, int y_base, uint32_t now_ms) {
    int top = draw_body(g, x, y_base, true, 0);
    g.drawBox(x, top + 5, 2, 4);                  // braço esquerdo parado
    if ((now_ms / 250) % 2) g.drawBox(x + 20, top - 4, 2, 6);  // braço direito em cima
    else g.drawBox(x + 20, top + 1, 4, 2);                      // braço direito de lado
    hole(g, x + 9, top + 8, 4, 1);                // boquinha reta
    // "?" quicando em cima da cabeça
    uint32_t p = now_ms % 600;
    int bounce = (int)(4 * p * (600 - p) * 4 / (600 * 600));  // 0..4 px
    g.setFont(u8g2_font_6x12_tf);
    int qy = top - 2 - bounce;
    if (qy > 18) g.drawStr(x + 8, qy, "?");
}

void mascot_typing(U8G2& g, int x, int y_base, uint32_t now_ms) {
    int top = y_base - 11;
    g.drawBox(x + 1, top, 10, 7);
    hole(g, x + 3, top + 2, 1, 2);
    hole(g, x + 7, top + 2, 1, 2);
    g.drawHLine(x - 1, y_base, 14);                // teclado
    bool left = (now_ms / 120) % 2;
    g.drawBox(left ? x - 1 : x, top + 5, 1, left ? 5 : 3);       // bracinho esquerdo
    g.drawBox(left ? x + 11 : x + 12, top + 5, 1, left ? 3 : 5); // bracinho direito
}

void mascot_small_sleep(U8G2& g, int x, int y_base, uint32_t now_ms) {
    int top = y_base - 8;
    g.drawBox(x + 1, top, 10, 7);
    hole(g, x + 3, top + 3, 2, 1);
    hole(g, x + 7, top + 3, 2, 1);
    g.drawHLine(x - 1, y_base, 14);
    if ((now_ms / 600) % 2) {
        g.setFont(u8g2_font_5x7_tf);
        g.drawStr(x + 11, top - 1, "z");
    }
}

void mascot_drop(U8G2& g, int x, int y_base, uint32_t t) {
    int h;  // altura dos pés acima do chão
    if (t < 600) {                       // queda: começa fora da tela, acelera
        float f = 1.0f - (float)t / 600.0f;
        h = (int)((y_base + 20) * f * f);
    } else if (t < 850) {                // 1o quique: 8 px
        uint32_t p = t - 600;
        h = (int)(4 * 8 * p * (250 - p) / (250 * 250));
    } else if (t < 1000) {               // 2o quique: 3 px
        uint32_t p = t - 850;
        h = (int)(4 * 3 * p * (150 - p) / (150 * 150));
    } else {
        h = 0;
    }
    if (t >= 600 && t < 680) {           // encolhe ao bater no chão
        draw_crouch(g, x, y_base);
        return;
    }
    draw_air(g, x, y_base - h);
}

void mascot_sleep_big(U8G2& g, int x, int y_base, uint32_t now_ms) {
    int breathe = 2 * ((now_ms / 1200) % 2);         // respira devagar: sobe 2 px
    int top = y_base - 30 - breathe;
    g.drawRBox(x + 4, top, 36, 24 + breathe, 3);     // corpo
    for (int i = 0; i < 4; i++) g.drawBox(x + 8 + i * 8, y_base - 6, 4, 6);  // perninhas
    hole(g, x + 12, top + 10, 6, 2);                 // olhos fechados
    hole(g, x + 26, top + 10, 6, 2);
    hole(g, x + 19, top + 17, 6, 1);                 // boquinha
    g.drawBox(x, top + 12, 4, 8);                    // bracinhos caídos
    g.drawBox(x + 40, top + 12, 4, 8);
    // "Z"s grandes subindo em fila
    g.setFont(u8g2_font_7x14B_tf);
    for (int i = 0; i < 3; i++) {
        uint32_t p = (now_ms + i * 700) % 2100;
        int rise = (int)(p * 18 / 2100);
        int zx = x + 44 + i * 9;
        int zy = top + 4 - rise;
        if (zy > 9 && zx < 122) g.drawStr(zx, zy, "Z");
    }
}

// Joguinho do pulo: correndo no chão (perninhas alternando a cada 100 ms) ou no ar
// (a pose de pulo, braços pra cima). foot_y = onde estão os pés.
void mascot_run(U8G2& g, int x, int foot_y, uint32_t now_ms, bool in_air) {
    if (in_air) {
        draw_air(g, x, foot_y);
        return;
    }
    int top = foot_y - 15;
    g.drawBox(x + 2, top, 18, 12);
    bool step = (now_ms / 100) % 2;
    for (int i = 0; i < 4; i++) {
        int h = ((i % 2) == step) ? 3 : 1;  // pernas alternadas: uma no chão, outra levantada
        g.drawBox(x + 4 + i * 4, top + 12, 2, h);
    }
    hole(g, x + 13, top + 3, 2, 3);  // olhando pra frente (os dois olhos pra direita)
    hole(g, x + 17, top + 3, 2, 3);
    g.drawBox(x, top + 5, 2, 3);     // bracinhos balançando
    g.drawBox(x + 20, top + 4 + (step ? 1 : 0), 2, 3);
}

// ---------- dança (app Musiquinhas) ----------

void mascot_dance(U8G2& g, int x, int y_base, uint32_t now_ms, uint16_t beat) {
    // 4 passos, um por tempo da música: inclina pra esquerda, pula, inclina pra direita, agacha
    uint8_t pose = beat % 4;
    uint32_t sub = now_ms % 250;  // balancinho dentro do tempo
    int lean = pose == 0 ? -2 : pose == 2 ? 2 : 0;
    int lift = pose == 1 ? 4 : 0;
    int squash = pose == 3 ? 2 : 0;
    int top = y_base - 15 - lift + squash;
    int bx = x + lean;

    g.drawBox(bx + 2, top, 18, 12 - squash);  // corpo
    for (int i = 0; i < 4; i++) {             // perninhas (abrem no agachado)
        int spread = pose == 3 ? (i < 2 ? -1 : 1) : 0;
        g.drawBox(x + 4 + i * 4 + spread, top + 12 - squash, 2, 3 + lift);
    }
    // bracinhos: pra cima do lado da inclinação, os dois no pulo, dos lados no agachado
    bool left_up = pose == 0 || pose == 1;
    bool right_up = pose == 2 || pose == 1;
    if (left_up) g.drawBox(bx, top - 3 - (sub < 125 ? 1 : 0), 2, 6);
    else g.drawBox(bx - 1, top + 5, 3, 2);
    if (right_up) g.drawBox(bx + 20, top - 3 - (sub >= 125 ? 1 : 0), 2, 6);
    else g.drawBox(bx + 20, top + 5, 3, 2);
    // olhos felizes (^ ^) e boca aberta cantando
    hole(g, bx + 6, top + 3, 1, 1);
    hole(g, bx + 7, top + 2, 1, 1);
    hole(g, bx + 8, top + 3, 1, 1);
    hole(g, bx + 13, top + 3, 1, 1);
    hole(g, bx + 14, top + 2, 1, 1);
    hole(g, bx + 15, top + 3, 1, 1);
    hole(g, bx + 9, top + 7 - squash / 2, 4, (beat % 2) ? 3 : 2);
    // sombra
    g.drawHLine(x + 11 - (9 - lift), y_base + 2, 18 - lift * 2);
}
