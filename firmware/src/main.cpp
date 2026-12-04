#include <Arduino.h>
#include <U8g2lib.h>
#include <Wire.h>

#include "anim.h"
#include "button.h"
#include "config.h"
#include "device_state.h"
#include "feedback.h"
#include "settings.h"
#include "settings_store.h"
#include "ui.h"

static U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, PIN_SCL, PIN_SDA);
static DeviceState state;
static Button button;

static char line[512];
static size_t line_len = 0;
static bool line_overflow = false;

static bool muted = false;
static uint32_t muted_at = 0;
static uint32_t last_draw = 0;
static uint8_t screen = SCREEN_USO;
static uint32_t slide_start = 0;  // quando a tela mudou (animação de deslizar)
static uint32_t boot_start = 0;   // animação de entrada roda até boot_start + BOOT_MS
static Idle idle;                 // descanso: bonequinho grande dormindo
static bool asleep = false;
static Settings cfg;              // Configurações (salvas na memória que não apaga)
static SettingsMenu menu;
static Game game;                 // joguinho do pulo (Configurações → Extras)
static bool playing = false;
static uint32_t game_last = 0;
static uint32_t best = 0;         // recorde (salvo na NVS)
static DoneTimeout done_timeout;  // "Pronto some" sozinho
static uint8_t renew_seen = 0;    // último "renew" do PC que já bipou

// Aplica as configurações no hardware (som, luz, brilho).
static void apply_settings() {
    feedback_set_sound(cfg.sound_on());
    feedback_set_led(cfg.led_on());
    oled.setContrast(cfg.contrast());
}

static void read_serial(uint32_t now) {
    while (Serial.available()) {
        char c = (char)Serial.read();
        if (c == '\n') {
            if (!line_overflow && line_len) {
                line[line_len] = '\0';
                state.apply(line, now);
            }
            line_len = 0;
            line_overflow = false;
        } else if (c != '\r') {
            if (line_len < sizeof(line) - 1) line[line_len++] = c;
            else line_overflow = true;  // linha grande demais: descarta inteira
        }
    }
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    pinMode(PIN_BUTTON, INPUT_PULLUP);
    feedback_begin();
    settings_load(cfg);
    best = settings_load_best();
    oled.begin();
    apply_settings();
    Serial.println("{\"t\":\"hello\",\"fw\":\"" FW_VERSION "\"}");
    boot_start = millis();
}

void loop() {
    uint32_t now = millis();
    read_serial(now);
    bool booting = now - boot_start < BOOT_MS;
    if (booting) idle.touch(now);

    ButtonEvent ev = button.update(now, digitalRead(PIN_BUTTON) == LOW);
    menu.set_accounts(state.nacct, state.acct_active);
    if (playing && ev != ButtonEvent::None) {
        // Jogando: clique pula (ou recomeça), segurar volta pro menu Extras.
        idle.touch(now);
        if (ev == ButtonEvent::Short) {
            game.press();
            feedback_click(now);
        } else {
            playing = false;
            menu.touch(now);
            feedback_click(now);
        }
        ev = ButtonEvent::None;
    }
    if (menu.is_open() && ev != ButtonEvent::None) {
        // Menu de configurações aberto: o botão só mexe nele.
        // O bipe do clique já usa o volume novo: desligou, confirma em silêncio.
        idle.touch(now);
        SettingsMenu::Action a = ev == ButtonEvent::Short ? menu.click(now) : menu.hold(cfg, now);
        if (a == SettingsMenu::Action::Saved) {
            settings_save(cfg);
            apply_settings();
        } else if (a == SettingsMenu::Action::Account) {
            // pede ao PC pra trocar (igual ao "Trocar conta" da bandeja); só id, nunca token
            const DeviceState::Account& x = state.acct[menu.draft()];
            Serial.printf("{\"t\":\"use_acct\",\"id\":\"%s\"}\n", x.id);
            state.acct_active = (int8_t)menu.draft();  // mostra já; o PC confirma em seguida
        } else if (a == SettingsMenu::Action::Game) {
            playing = true;
            game.reset(esp_random());
            game_last = now;
        } else if (a == SettingsMenu::Action::Exit) {
            slide_start = now;  // tela CONFIG volta deslizando
        }
        feedback_click(now);
        ev = ButtonEvent::None;
    }
    switch (ev) {
        case ButtonEvent::Short:
            feedback_click(now);
            idle.touch(now);
            if (asleep) {
                // primeiro clique só acorda, sem trocar de tela
            } else if (alert_visible(state, now, booting)) {
                state.ack();
                Serial.println("{\"t\":\"ack\"}");
            } else if (!booting && pc_connected(state, now)) {
                screen = (screen + 1) % SCREEN_COUNT;  // Uso → Sessões → Agora → Ritmo → Config
                slide_start = now;
            }
            break;
        case ButtonEvent::Long:
            feedback_click(now);
            idle.touch(now);
            if (screen == SCREEN_CONFIG && !booting && !asleep && pc_connected(state, now) &&
                !alert_visible(state, now, booting)) {
                menu.open(now);  // segurar na tela CONFIG abre o menu
                slide_start = now;
                break;
            }
            muted = !muted;
            muted_at = now;
            break;
        default:
            break;
    }
    if (muted && now - muted_at > MUTE_MS) muted = false;
    if (playing) {
        bool was_over = game.state() == Game::State::Over;
        game.step(now - game_last);
        game_last = now;
        if (!was_over && game.state() == Game::State::Over) {
            feedback_beep(now, 300, 250);  // bateu: bipe grave
            if (game.score() > best) {
                best = game.score();
                settings_save_best(best);
            }
        }
        menu.touch(now);
        idle.touch(now);
    }
    menu.update(now);  // 1 min sem botão: fecha sem salvar
    asleep = !booting && !menu.is_open() && idle.update(state, now, cfg.sleep_after_ms());

    // Limite renovou: bip (só mensagens novas do PC; nada é repetido ao reconectar)
    if (state.renew_count != renew_seen) {
        renew_seen = state.renew_count;
        if (!booting) feedback_renew(now);
    }

    // "Pronto some": tira o alerta "pronto" da frente depois do tempo escolhido
    if (done_timeout.due(state, now, cfg.done_timeout_ms()) && alert_visible(state, now, booting)) {
        state.ack();
        Serial.println("{\"t\":\"ack\"}");
    }

    // Entrada animada sem travar: a serial e o botão continuam sendo lidos acima.
    if (booting) feedback_boot(now - boot_start);
    else feedback_update(state, now, muted, pc_connected(state, now));

    if (now - last_draw >= 50) {
        last_draw = now;
        if (booting) ui_boot(oled, now - boot_start);
        else ui_draw(oled, state, now, muted, screen, slide_start, asleep, cfg, menu,
                     playing ? &game : nullptr, best);
    }
}
