#pragma once
#include <U8g2lib.h>

#include "apps.h"

// Tela "Musiquinhas" (Configurações > Extras): o MiniClaude toca melodias no buzzer e dança.
// Lista: clique = próxima (a última opção é "Voltar"), segurar = tocar / voltar.
// Tocando: clique = para, segurar = para e volta pras Extras.
void tunes_open();
// false = saiu (voltar pras Extras).
bool tunes_button(ButtonEvent ev, uint32_t now_ms);
void tunes_update(uint32_t now_ms);
void tunes_draw(U8G2& g, AppContext& c, uint32_t now_ms);
bool tunes_playing();
