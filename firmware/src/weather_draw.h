#pragma once
#include <U8g2lib.h>

// Ícones do clima desenhados à mão. icon: C limpo, P poucas nuvens, N nublado, F neblina,
// R chuva, S neve, T trovoada. day = false troca o sol pela lua.
// Grande: 32x32 a partir de (x, y), animado. Pequeno: 12x12.
void weather_icon_big(U8G2& g, int x, int y, char icon, bool day, uint32_t now_ms);
void weather_icon_small(U8G2& g, int x, int y, char icon, bool day);
// "30" + bolinha de grau, com a fonte atual; devolve a largura usada.
int weather_draw_temp(U8G2& g, int x, int y_base, int temp);
