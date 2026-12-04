#include <Arduino.h>
#include <U8g2lib.h>
#include <Wire.h>

#include "anim.h"
#include "apps.h"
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
static uint32_t boot_start = 0;   // animação de entrada roda até boot_start + BOOT_MS
static Idle idle;                 // descanso: bonequinho grande dormindo
static bool asleep = false;
static Settings cfg;              // Configurações (salvas na memória que não apaga)
static DoneTimeout done_timeout;  // "Pronto some" sozinho
static uint8_t renew_seen = 0;    // último "renew" do PC que já bipou
static AppLauncher launcher(1);  // menu de apps (tela inicial); a lista vem de apps_visible

// Aplica as configurações no hardware (som, luz, brilho).
static void apply_settings() {
    feedback_set_sound(cfg.sound_on());
    feedback_set_led(cfg.led_on());
    oled.setContrast(cfg.contrast());
}

static AppContext ctx{state, cfg, false, apply_settings};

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
    apps_visible_update(state.apps_on);
    launcher.set_apps(apps_visible_count(), 0);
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

    // App instalado/removido no PC: o menu muda (o app aberto continua, se ainda existe)
    const App* front = &app_at(launcher.current());
    if (apps_visible_update(state.apps_on))
        launcher.set_apps(apps_visible_count(), apps_visible_pos(front));

    // Bomba do CS2 plantada: tela cheia por cima de tudo (menos config/jogo e alertas)
    Cs2Overlay bomb = Cs2Overlay::None;
    if (!booting && (state.apps_on & APP_BIT_CS2)) bomb = cs2_overlay(state.cs2, now);
    if (bomb != Cs2Overlay::None) idle.touch(now);  // acorda e não dorme

    const App& app = app_at(launcher.current());
    bool open = launcher.is_open();
    bool busy = open && app.busy && app.busy();  // menu de config / jogo: o botão é só dele
    ctx.muted = muted || !cfg.sound_on();  // alto-falante com X também com o volume desligado

    ButtonEvent ev = button.update(now, digitalRead(PIN_BUTTON) == LOW);
    if (ev != ButtonEvent::None) {
        idle.touch(now);
        if (booting) {
            // entrando: o botão ainda não faz nada
        } else if (busy) {
            if (app.button(ctx, ev, now) == AppResult::Exit) launcher.close(now);
        } else if (asleep) {
            // primeiro aperto só acorda
        } else if (alert_visible(state, now, booting)) {
            // alerta na frente: clique = "vi" (tira); segurar = silencia por 1 hora (ou volta o som)
            if (ev == ButtonEvent::Short) {
                state.ack();
                Serial.println("{\"t\":\"ack\"}");
            } else {
                muted = !muted;
                muted_at = now;
            }
        } else if (bomb != Cs2Overlay::None) {
            cs2_quiet(state.cs2);  // qualquer aperto cala os bips desta bomba
        } else if (open) {
            if (app.button(ctx, ev, now) == AppResult::Exit) launcher.close(now);
        } else if (ev == ButtonEvent::Short) {
            launcher.click(now);  // próximo app
        } else {
            launcher.hold(now);   // abre o app da frente
            app_at(launcher.current()).open(ctx, now);
        }
        feedback_click(now);  // depois: o bipe já usa o volume novo (desligou, confirma em silêncio)
    }
    if (muted && now - muted_at > MUTE_MS) muted = false;

    const App& cur = app_at(launcher.current());
    if (launcher.is_open() && cur.update && cur.update(ctx, now) == AppResult::Exit) launcher.close(now);
    busy = launcher.is_open() && cur.busy && cur.busy();
    if (busy) idle.touch(now);  // mexendo nas configurações ou jogando: não dorme
    if (launcher.is_open() && cur.awake && cur.awake(ctx, now)) idle.touch(now);  // ex.: música tocando
    asleep = !booting && !busy && idle.update(state, now, cfg.sleep_after_ms());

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
    else {
        feedback_set_bomb(busy ? Cs2Overlay::None : bomb, cs2_bomb_left_ms(state.cs2, now),
                          cs2_is_quiet(state.cs2));
        feedback_update(state, now, muted, pc_connected(state, now));
    }

    if (now - last_draw >= 50) {
        last_draw = now;
        if (booting) {
            ui_boot(oled, now - boot_start);
        } else {
            // Prioridade: app ocupado (config/jogo) > alerta > bomba do CS2 > descanso > app aberto > menu
            oled.clearBuffer();
            oled.setFontMode(1);
            if (busy) cur.draw(oled, ctx, now);
            else if (alert_visible(state, now, booting)) ui_alert(oled, state, now, ctx.muted);
            else if (bomb != Cs2Overlay::None) cs2_bomb_draw(oled, ctx, now);
            else if (asleep) ui_asleep(oled, now);
            else if (launcher.is_open()) cur.draw(oled, ctx, now);
            else launcher_draw(oled, ctx, launcher, now);
            oled.sendBuffer();
        }
    }
}
