#pragma once
#include <U8g2lib.h>

#include "button.h"
#include "device_state.h"
#include "launcher.h"
#include "settings.h"

// Menu de apps (tela inicial, tipo celular) e os apps.
//
// Regra do botão, igual em todo lugar:
//   clique  = próxima coisa (próximo app, próxima tela, próxima opção)
//   segurar = escolher; quando não tem nada pra escolher, segurar = voltar pro menu
//
// Pra acrescentar um app: escreva as funções dele num app_xxx.cpp, declare o App aqui
// embaixo e ponha uma linha na lista APPS em apps.cpp. O menu já mostra ícone e nome.

// O que os apps podem usar do aparelho.
struct AppContext {
    DeviceState& state;
    Settings& cfg;
    bool muted;               // alto-falante com X na barra de cima
    void (*apply_settings)(); // aplica volume/brilho/luz no hardware
};

enum class AppResult : uint8_t { Stay, Exit };  // Exit = voltar pro menu

struct App {
    const char* name;  // embaixo do ícone (até ~20 letras)
    // Ícone de 32x32 com o canto de cima à esquerda em (x, y). Pode ser animado.
    void (*icon)(U8G2& g, int x, int y, uint32_t now_ms);
    void (*open)(AppContext& c, uint32_t now_ms);  // segurou no menu
    // Clique ou segurar com o app aberto (alertas e descanso já foram tratados antes).
    AppResult (*button)(AppContext& c, ButtonEvent ev, uint32_t now_ms);
    AppResult (*update)(AppContext& c, uint32_t now_ms);  // toda volta do loop; pode ser nullptr
    void (*draw)(U8G2& g, AppContext& c, uint32_t now_ms);
    // true = o app está usando o botão pra algo que não pode ser interrompido (menu de
    // configurações aberto, jogo): alertas e descanso esperam ele sair. nullptr = false.
    bool (*busy)();
};

extern const App APP_CLAUDE;
extern const App APP_SETTINGS;

extern const App* const APPS[];
extern const uint8_t APP_COUNT;

// Desenha o menu de apps (barra de cima com bolinhas + ícone e nome do app da frente).
void launcher_draw(U8G2& g, AppContext& c, const AppLauncher& l, uint32_t now_ms);
