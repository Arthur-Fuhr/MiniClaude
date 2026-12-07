#include <Arduino.h>
#include <U8g2lib.h>
#include <Wire.h>
#include <string.h>

#include "anim.h"
#include "apps.h"
#include "button.h"
#include "config.h"
#include "device_state.h"
#include "feedback.h"
#include "multi_click.h"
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
static uint8_t meeting_seen = 0;  // último aviso de reunião do Teams que já bipou
// Ligou e o PC não mandou nada nesse tempo: provavelmente não tem o programa instalado.
static const uint32_t INSTALL_AFTER_MS = 15000;
static bool install_hidden = false;  // botão apertado na tela "Instale o MiniClaude"
static MultiClick perm_clicks;    // pedido de permissão: 1 clique = sim, 2 = decidir no PC
static uint16_t perm_seen = 0;    // último pedido que já acordou a tela

// Responde a pergunta de múltipla escolha: índices escolhidos, ou "pc".
static void ask_answer(bool pc) {
    if (pc) {
        Serial.printf("{\"t\":\"ask\",\"id\":%u,\"a\":\"pc\"}\n", (unsigned)state.ask.id);
    } else {
        String a;
        for (uint8_t k = 0; k < state.ask.nopt; k++) {
            bool pick = state.ask.multi ? (state.ask.marked >> k) & 1 : k == state.ask.cursor;
            if (!pick) continue;
            if (a.length()) a += ",";
            a += k;
        }
        Serial.printf("{\"t\":\"ask\",\"id\":%u,\"a\":[%s]}\n", (unsigned)state.ask.id, a.c_str());
    }
    state.ask.active = false;
}

// Responde o pedido de permissão do Claude Code e tira da tela.
static void perm_answer(const char* a) {
    Serial.printf("{\"t\":\"perm\",\"id\":%u,\"a\":\"%s\"}\n", (unsigned)state.perm.id, a);
    state.perm.active = false;
    perm_clicks.reset();
}
static AppLauncher launcher(1);  // menu de apps (tela inicial); a lista vem de apps_visible

// Aplica as configurações no hardware (som, luz, brilho).
static void apply_settings() {
    feedback_set_sound(cfg.sound_on());
    feedback_set_led(cfg.led_level());
    oled.setContrast(cfg.contrast());
}

static AppContext ctx{state, cfg, false, apply_settings};

static const char* const HELLO_LINE = "{\"t\":\"hello\",\"fw\":\"" FW_VERSION "\"}";

static void read_serial(uint32_t now) {
    while (Serial.available()) {
        char c = (char)Serial.read();
        if (c == '\n') {
            if (!line_overflow && line_len) {
                line[line_len] = '\0';
                // o PC pergunta quem está aí (atualizador): responde a versão
                if (strstr(line, "\"t\":\"ping\"")) Serial.println(HELLO_LINE);
                else state.apply(line, now);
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
    prefs_load_all();
    apps_visible_update(state.apps_on);
    launcher.set_apps(apps_visible_count(), 0);
    oled.setBusClock(800000);  // I2C rápido: mandar a tela trava o loop menos tempo (o botão é lido mais vezes)
    oled.begin();
    apply_settings();
    Serial.println(HELLO_LINE);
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
    bool prefs_open = app_prefs_is_open();  // ajustes do app por cima dele
    // menu de config / jogo / ajustes: o botão é só deles
    bool busy = prefs_open || (open && app.busy && app.busy());
    // Alertas do Claude só aparecem dentro do app Claude (fora dele: LED ou nada, e o
    // pontinho no ícone do menu). Assim não atrapalham no jogo.
    bool alert_here = open && &app == &APP_CLAUDE && alert_visible(state, now, booting);
    ctx.muted = muted || !cfg.sound_on();  // alto-falante com X também com o volume desligado

    ButtonEvent ev = button.update(now, digitalRead(PIN_BUTTON) == LOW);
    if (ev != ButtonEvent::None) {
        idle.touch(now);
        if (booting) {
            // entrando: o botão ainda não faz nada
        } else if (!install_hidden && state.last_msg_ms == 0 && now > INSTALL_AFTER_MS) {
            install_hidden = true;  // qualquer aperto esconde e libera o aparelho (jogo, músicas)
        } else if (state.ask_active(now)) {
            // pergunta na frente: clique = próximo item, segurar = escolhe (marca, se várias)
            DeviceState::Ask& q = state.ask;
            if (ev == ButtonEvent::Short) q.cursor = (q.cursor + 1) % q.items();
            else if (ev == ButtonEvent::Long) {
                if (q.on_pc()) ask_answer(true);
                else if (q.on_confirm()) { if (q.marked) ask_answer(false); }
                else if (q.multi) q.marked ^= (uint8_t)(1u << q.cursor);
                else ask_answer(false);
            }
        } else if (state.perm_active(now)) {
            // pedido de permissão na frente: clique = aprova (2 cliques = decidir no PC),
            // segurar = recusa
            if (ev == ButtonEvent::Long) perm_answer("deny");
            else if (ev == ButtonEvent::Short && perm_clicks.click(now)) perm_answer("pc");
        } else if (prefs_open) {
            app_prefs_button(ev, now);
        } else if (busy) {
            if (ev != ButtonEvent::VeryLong && app.button(ctx, ev, now) == AppResult::Exit)
                launcher.close(now);
        } else if (asleep) {
            // primeiro aperto só acorda
        } else if (ev == ButtonEvent::VeryLong) {
            // segurou 3 s (o "segurar" de 1,5 s já abriu ou fechou o app): ajustes do app
            if (!alert_here && bomb == Cs2Overlay::None && app.prefs) {
                if (!launcher.is_open()) {
                    launcher.hold(now);
                    app.open(ctx, now);
                }
                app_prefs_open(app, now);
            }
        } else if (alert_here) {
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
    if (app_prefs_is_open()) app_prefs_update(now);
    else if (launcher.is_open() && cur.update && cur.update(ctx, now) == AppResult::Exit)
        launcher.close(now);
    busy = app_prefs_is_open() || (launcher.is_open() && cur.busy && cur.busy());
    bool in_claude = launcher.is_open() && &cur == &APP_CLAUDE;
    alert_here = in_claude && alert_visible(state, now, booting);
    if (busy) idle.touch(now);  // mexendo nas configurações ou jogando: não dorme
    if (launcher.is_open() && cur.awake && cur.awake(ctx, now)) idle.touch(now);  // ex.: música tocando
    // Descanso: o do app da frente (aberto ou no menu); quem não tem usa o do Claude.
    uint32_t sleep_ms = prefs_sleep_ms(cur.prefs ? *cur.prefs : PREFS_CLAUDE);
    asleep = !booting && !busy && idle.update(state, now, sleep_ms, &cur == &APP_CLAUDE);

    // Limite renovou: bip (só mensagens novas do PC; nada é repetido ao reconectar)
    if (state.renew_count != renew_seen) {
        renew_seen = state.renew_count;
        if (!booting) feedback_renew(now);
    }

    static uint16_t ask_seen = 0;
    if (state.ask_active(now) && state.ask.id != ask_seen) {
        ask_seen = state.ask.id;
        idle.touch(now);  // pergunta nova: acorda a tela
    }

    // Pedido de permissão: acorda a tela; cliques contados viram a resposta
    if (state.perm_active(now)) {
        if (state.perm.id != perm_seen) {
            perm_seen = state.perm.id;
            perm_clicks.reset();
            idle.touch(now);
        }
        uint8_t n = perm_clicks.update(now);
        if (n == 1) perm_answer("allow");
        else if (n > 1) perm_answer("pc");
    }

    // Reunião do Teams em 5 min: bipe (uma vez por reunião), se o app está instalado
    if (state.tm.alert_seq != meeting_seen) {
        meeting_seen = state.tm.alert_seq;
        if (!booting && (state.apps_on & APP_BIT_TEAMS)) {
            feedback_meeting(now);
            idle.touch(now);  // acorda a tela
        }
    }

    // Alertas do Claude somem sozinhos em 30 s (para de piscar o LED); o PC esquece também
    for (uint8_t k = state.expire_alerts(now); k; k--) Serial.println("{\"t\":\"ack\"}");

    // "Pronto some": tira o alerta "pronto" da frente depois do tempo escolhido
    // (conta a partir de quando o alerta aparece no app Claude, não de quando chegou)
    if (alert_here && done_timeout.due(state, now, claude_done_timeout_ms())) {
        state.ack();
        Serial.println("{\"t\":\"ack\"}");
    }

    // Entrada animada sem travar: a serial e o botão continuam sendo lidos acima.
    if (booting) feedback_boot(now - boot_start);
    else {
        feedback_set_bomb(busy ? Cs2Overlay::None : bomb, cs2_bomb_left_ms(state.cs2, now),
                          cs2_is_quiet(state.cs2) || !cs2_bomb_beep_on());
        bool tm_on = state.apps_on & APP_BIT_TEAMS;
        feedback_set_mic_off(((state.apps_on & APP_BIT_DISCORD) && discord_mic_off(state.dc, now)) ||
                             (tm_on && teams_mic_off(state.tm, now)));
        uint8_t r = 0, g = 0, b = 0;
        bool in_teams = launcher.is_open() && &cur == &APP_TEAMS && teams_active(state.tm, now) &&
                        state.tm.st == 'o' && teams_presence_color(state.tm.pr, r, g, b);
        feedback_set_teams(tm_on && teams_soon(state.tm, now), in_teams, r, g, b);
        feedback_set_perm(state.perm_active(now) || state.ask_active(now));
        feedback_update(state, now, muted, pc_connected(state, now),
                        in_claude || claude_led_outside());
    }

    if (now - last_draw >= 50) {
        last_draw = now;
        if (booting) {
            ui_boot(oled, now - boot_start);
        } else {
            // Prioridade: ajustes do app > app ocupado (config/jogo) > alerta (só no app Claude)
            //             > bomba do CS2 > descanso > app aberto > menu
            oled.clearBuffer();
            oled.setFontMode(1);
            if (!install_hidden && state.last_msg_ms == 0 && now > INSTALL_AFTER_MS)
                ui_install(oled, now);  // nada do PC desde que ligou: sem o programa
            else if (state.ask_active(now)) ui_ask(oled, state, now);
            else if (state.perm_active(now)) ui_permission(oled, state, now);
            else if (app_prefs_is_open()) app_prefs_draw(oled, ctx, now);
            else if (busy) cur.draw(oled, ctx, now);
            else if (alert_here) ui_alert(oled, state, now, ctx.muted);
            else if (bomb != Cs2Overlay::None) cs2_bomb_draw(oled, ctx, now);
            else if (asleep) ui_asleep(oled, state, now);
            else if (launcher.is_open()) cur.draw(oled, ctx, now);
            else launcher_draw(oled, ctx, launcher, now);
            // segurando depois de abrir/fechar o app: barrinha "segure: ajustes"
            if (!state.perm_active(now) && !state.ask_active(now) && !busy && !asleep && !alert_here && bomb == Cs2Overlay::None && cur.prefs)
                ui_hold_hint(oled, button.held_ms(now));
            oled.sendBuffer();
        }
    }
}
