#pragma once
#include <U8g2lib.h>

// Bonequinho pulando (alerta "pronto"). Ocupa uns 22 px de largura a partir de x
// e uns 16 px de altura acima de y_base (o chão), mais até 9 px de pulo.
// Ciclo de 800 ms:
//   0..119 ms   agachado no chão (corpo achatado, pernas curtas, olhos fechados)
//   120..799 ms no ar, em parábola até 9 px de altura (braços para cima)
// A sombra no chão encolhe quando ele está mais alto.
void mascot_draw(U8G2& g, int x, int y_base, uint32_t now_ms);
