#pragma once
#include <U8g2lib.h>

#include "button.h"
#include "device_state.h"
#include "launcher.h"
#include "prefs.h"
#include "settings.h"

// Menu de apps (tela inicial, tipo celular) e os apps.
//
// Regra do botão, igual em todo lugar:
//   clique  = próxima coisa (próximo app, próxima tela, próxima opção)
//   segurar = escolher; quando não tem nada pra escolher, segurar = voltar pro menu
//   segurar 3 s (dentro do app ou no ícone dele no menu) = ajustes do app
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
    // true = a tela não dorme agora (ex.: música tocando). nullptr = segue o descanso normal.
    bool (*awake)(const AppContext& c, uint32_t now_ms);
    // Ajustes do app (prefs.h), abertos segurando 3 s. nullptr = o app não tem.
    AppPrefs* prefs;
};

extern const App APP_CLAUDE;
extern const App APP_CS2;
extern const App APP_MUSIC;
extern const App APP_DISCORD;
extern const App APP_MONITOR;
extern const App APP_TEAMS;
extern const App APP_WEATHER;
extern const App APP_HOME;
extern const App APP_SETTINGS;

// Todos os apps que existem, na ordem do menu. APP_BITS[i] = bit do app opcional (cs2.h),
// 0 = sempre aparece. O menu só mostra os opcionais que o PC disse estarem instalados.
extern const App* const APPS[];
extern const uint8_t APP_BITS[];
extern const uint8_t APP_COUNT;
static constexpr uint8_t MAX_APPS = 12;

// Apps que aparecem agora (índices em APPS). apps_visible_update devolve true se mudou.
bool apps_visible_update(uint8_t on_mask);
uint8_t apps_visible_count();
const App& app_at(uint8_t pos);  // pos = posição no menu (a do AppLauncher)
int apps_visible_pos(const App* a);  // posição do app no menu, -1 se não aparece

// Ajustes do app (por cima dele, como as Configurações): o botão é só deles enquanto abertos.
void app_prefs_open(const App& a, uint32_t now_ms);
bool app_prefs_is_open();
void app_prefs_button(ButtonEvent ev, uint32_t now_ms);
void app_prefs_update(uint32_t now_ms);
void app_prefs_draw(U8G2& g, AppContext& c, uint32_t now_ms);

// Desenha o menu de apps (barra de cima com bolinhas + ícone e nome do app da frente).
void launcher_draw(U8G2& g, AppContext& c, const AppLauncher& l, uint32_t now_ms);

// CS2: bomba em tela cheia (por cima de tudo, como os alertas) e o "calar" dela.
void cs2_bomb_draw(U8G2& g, AppContext& c, uint32_t now_ms);
void cs2_quiet(const Cs2& c);     // cala os bips desta bomba
bool cs2_is_quiet(const Cs2& c);
