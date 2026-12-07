#pragma once
#include <U8g2lib.h>

// Bonequinho pulando (alerta "pronto"). Ocupa uns 22 px de largura a partir de x
// e uns 16 px de altura acima de y_base (o chão), mais até 9 px de pulo.
// Ciclo de 800 ms:
//   0..119 ms   agachado no chão (corpo achatado, pernas curtas, olhos fechados)
//   120..799 ms no ar, em parábola até 9 px de altura (braços para cima)
// A sombra no chão encolhe quando ele está mais alto.
void mascot_draw(U8G2& g, int x, int y_base, uint32_t now_ms);

// Mesmo bonequinho em pé, olhos fechados, respirando devagar (o corpo sobe 1 px),
// com "z"s subindo da cabeça. Usado em "sem conexão" e na tela Agora parado.
void mascot_sleep(U8G2& g, int x, int y_base, uint32_t now_ms);

// Acenando (braço direito sobe e desce a cada 250 ms) com um "?" quicando em cima
// da cabeça. Usado no alerta "esperando você".
void mascot_wave(U8G2& g, int x, int y_base, uint32_t now_ms);

// Versão pequena (12x12 px) digitando: bracinhos alternam batendo num teclado.
// Usado no canto da tela Agora enquanto o Claude trabalha.
void mascot_typing(U8G2& g, int x, int y_base, uint32_t now_ms);

// Versão pequena dormindo (12x12 px) com um "z" piscando. Tela Agora parada.
void mascot_small_sleep(U8G2& g, int x, int y_base, uint32_t now_ms);

// Tela de descanso: bonequinho grande (o dobro) dormindo, respirando, com "Z"s subindo.
// Ocupa ~44x30 px a partir de x, com os pés em y_base.
void mascot_sleep_big(U8G2& g, int x, int y_base, uint32_t now_ms);

// Entrada: cai do alto (y = -20) até o chão em ~600 ms e quica duas vezes.
// t_ms = tempo desde que a animação começou.
void mascot_drop(U8G2& g, int x, int y_base, uint32_t t_ms);

// Joguinho do pulo: correndo (perninhas alternando) ou no ar (braços pra cima).
// ~22x16 px a partir de x, com os pés em foot_y.
void mascot_run(U8G2& g, int x, int foot_y, uint32_t now_ms, bool in_air);

// Dançando no ritmo (app Musiquinhas): beat = tempo da música (semínima), troca a pose a
// cada tempo. ~24x20 px a partir de x, com os pés em y_base.
void mascot_dance(U8G2& g, int x, int y_base, uint32_t now_ms, uint16_t beat);
