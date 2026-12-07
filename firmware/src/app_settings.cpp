// App "Configurações" (gerais, valem pro aparelho todo): Volume, Brilho, Luz, Conta, Extras
// com o jogo do pulo e as Musiquinhas, e Voltar. O que é de cada app fica nos ajustes dele (prefs.h). Navegação em settings.h.
// "Voltar" (ou 1 min sem botão) volta pro menu de apps.
#include <Arduino.h>
#include <math.h>

#include "apps.h"
#include "feedback.h"
#include "game.h"
#include "settings_store.h"
#include "tunes_screen.h"
#include "ui.h"

static SettingsMenu menu;
static Game game;
static bool playing = false;  // jogo do pulo aberto
static bool tunes = false;    // Musiquinhas abertas
static uint32_t game_last = 0;
static uint32_t best = 0;  // recorde (salvo na NVS)
static bool best_loaded = false;

// Ícone: quadrado arredondado com uma engrenagem vazada girando devagar.
static void icon(U8G2& g, int x, int y, uint32_t now_ms) {
    g.drawRBox(x, y, 32, 32, 6);
    int cx = x + 16, cy = y + 16;
    float a0 = (float)(now_ms % 8000) / 8000.0f * 2.0f * (float)M_PI;  // 1 volta a cada 8 s
    g.setDrawColor(0);
    g.drawDisc(cx, cy, 8);
    for (int i = 0; i < 8; i++) {
        float a = a0 + i * (float)M_PI / 4.0f;
        g.drawDisc(cx + (int)lroundf(10.0f * cosf(a)), cy + (int)lroundf(10.0f * sinf(a)), 2);
    }
    g.setDrawColor(1);
    g.drawDisc(cx, cy, 3);
}

static void open(AppContext&, uint32_t now_ms) {
    if (!best_loaded) {
        best = settings_load_best();
        best_loaded = true;
    }
    playing = false;
    tunes = false;
    menu.open(now_ms);
}

static AppResult button(AppContext& c, ButtonEvent ev, uint32_t now_ms) {
    if (tunes) {
        tunes = tunes_button(ev, now_ms);  // false = voltou pras Extras
        menu.touch(now_ms);
        return AppResult::Stay;
    }
    if (playing) {
        // Jogando: clique pula (ou recomeça), segurar volta pro Extras.
        if (ev == ButtonEvent::Short) game.press();
        else playing = false;
        menu.touch(now_ms);
        return AppResult::Stay;
    }
    menu.set_accounts(c.state.nacct, c.state.acct_active);
    SettingsMenu::Action a = ev == ButtonEvent::Short ? menu.click(now_ms) : menu.hold(c.cfg, now_ms);
    switch (a) {
        case SettingsMenu::Action::Saved:
            settings_save(c.cfg);
            c.apply_settings();
            break;
        case SettingsMenu::Action::Account: {
            // pede ao PC pra trocar (igual ao "Trocar conta" da bandeja); só id, nunca token
            const DeviceState::Account& x = c.state.acct[menu.draft()];
            Serial.printf("{\"t\":\"use_acct\",\"id\":\"%s\"}\n", x.id);
            c.state.acct_active = (int8_t)menu.draft();  // mostra já; o PC confirma em seguida
            break;
        }
        case SettingsMenu::Action::Game:
            playing = true;
            game.reset(esp_random());
            game_last = now_ms;
            break;
        case SettingsMenu::Action::Tunes:
            tunes = true;
            tunes_open();
            break;
        case SettingsMenu::Action::Exit:
            return AppResult::Exit;
        default:
            break;
    }
    return menu.is_open() ? AppResult::Stay : AppResult::Exit;
}

static AppResult update(AppContext& c, uint32_t now_ms) {
    menu.set_accounts(c.state.nacct, c.state.acct_active);
    if (playing) {
        bool was_over = game.state() == Game::State::Over;
        game.step(now_ms - game_last);
        game_last = now_ms;
        if (!was_over && game.state() == Game::State::Over) {
            feedback_beep(now_ms, 300, 250);  // bateu: bipe grave
            if (game.score() > best) {
                best = game.score();
                settings_save_best(best);
            }
        }
        menu.touch(now_ms);
    }
    if (tunes) {
        tunes_update(now_ms);
        menu.touch(now_ms);
    }
    if (menu.update(now_ms)) return AppResult::Exit;  // 1 min sem botão: fecha sem salvar
    return menu.is_open() ? AppResult::Stay : AppResult::Exit;
}

static void draw(U8G2& g, AppContext& c, uint32_t now_ms) {
    if (tunes) tunes_draw(g, c, now_ms);
    else if (playing) ui_game(g, game, best, now_ms);
    else ui_settings(g, c.state, now_ms, c.muted, c.cfg, menu);
}

static bool busy() { return menu.is_open(); }

const App APP_SETTINGS = {"Configuracoes", icon, open, button, update, draw, busy};
