#include <unity.h>
#include <cstring>

#include "button.h"
#include "device_state.h"
#include "format.h"
#include "game.h"
#include "anim.h"
#include "settings.h"
#include "launcher.h"
#include "cs2.h"
#include "music.h"
#include "prefs.h"
#include "monitor.h"

void setUp() {}
void tearDown() {}

// ---------- format ----------
void test_format_tokens() {
    TEST_ASSERT_EQUAL_STRING("999", format_tokens(999).c_str());
    TEST_ASSERT_EQUAL_STRING("12,3k", format_tokens(12345).c_str());
    TEST_ASSERT_EQUAL_STRING("1,2M", format_tokens(1234567).c_str());
    TEST_ASSERT_EQUAL_STRING("1,9M", format_tokens(1999999).c_str());
    TEST_ASSERT_EQUAL_STRING("0", format_tokens(0).c_str());
}

void test_format_duration() {
    TEST_ASSERT_EQUAL_STRING("1h42", format_duration(6120).c_str());
    TEST_ASSERT_EQUAL_STRING("5m", format_duration(300).c_str());
    TEST_ASSERT_EQUAL_STRING("1h05", format_duration(3900).c_str());
    TEST_ASSERT_EQUAL_STRING("--", format_duration(-1).c_str());
}

void test_format_pct() {
    TEST_ASSERT_EQUAL_STRING("--%", format_pct(-1).c_str());
    TEST_ASSERT_EQUAL_STRING("78%", format_pct(78).c_str());
    TEST_ASSERT_EQUAL_STRING("100%", format_pct(130).c_str());
}

// ---------- button ----------
void test_button_bounce_is_ignored() {
    Button b;
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(0, true));
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(10, false));
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(100, false));
}

void test_button_short_press() {
    Button b;
    b.update(0, true);
    b.update(50, true);
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(100, true));
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(150, false));   // soltou: espera o debounce
    TEST_ASSERT_EQUAL(ButtonEvent::Short, b.update(190, false));
    TEST_ASSERT_EQUAL(ButtonEvent::None, b.update(250, false));   // só uma vez
}

void test_button_long_press_once() {
    Button b;
    int longs = 0, shorts = 0;
    for (uint32_t t = 0; t <= 1600; t += 10) {
        ButtonEvent e = b.update(t, true);
        if (e == ButtonEvent::Long) longs++;
        if (e == ButtonEvent::Short) shorts++;
    }
    for (uint32_t t = 1610; t <= 1700; t += 10) {
        if (b.update(t, false) == ButtonEvent::Short) shorts++;
    }
    TEST_ASSERT_EQUAL(1, longs);
    TEST_ASSERT_EQUAL(0, shorts);
}

// ---------- device state ----------
void test_usage_null_becomes_minus_one() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"usage\",\"h5\":null,\"wk\":31,\"tok\":1234567,\"rst\":null}", 10));
    TEST_ASSERT_EQUAL(-1, s.h5);
    TEST_ASSERT_EQUAL(31, s.wk);
    TEST_ASSERT_EQUAL_UINT64(1234567, s.tok);
    TEST_ASSERT_EQUAL(-1, s.rst);
    TEST_ASSERT_EQUAL_UINT32(10, s.last_msg_ms);
}

static void alert(DeviceState& s, const char* kind, const char* sid) {
    char buf[128];
    snprintf(buf, sizeof buf, "{\"t\":\"alert\",\"kind\":\"%s\",\"proj\":\"P%s\",\"sid\":\"%s\"}", kind, sid, sid);
    TEST_ASSERT_TRUE(s.apply(buf, 1));
}

void test_alert_queue_and_clear() {
    DeviceState s;
    alert(s, "done", "aaaa");
    alert(s, "waiting", "bbbb");
    TEST_ASSERT_EQUAL(2, s.qlen);
    TEST_ASSERT_EQUAL_CHAR('d', s.current()->kind);
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"clear\",\"sid\":\"aaaa\"}", 2));
    TEST_ASSERT_EQUAL(1, s.qlen);
    TEST_ASSERT_EQUAL_STRING("bbbb", s.current()->sid);
    TEST_ASSERT_EQUAL_CHAR('w', s.current()->kind);
    TEST_ASSERT_EQUAL_STRING("Pbbbb", s.current()->proj);
}

void test_same_sid_replaces() {
    DeviceState s;
    alert(s, "waiting", "aaaa");
    alert(s, "done", "aaaa");
    TEST_ASSERT_EQUAL(1, s.qlen);
    TEST_ASSERT_EQUAL_CHAR('d', s.current()->kind);
}

void test_queue_caps_at_four_dropping_oldest() {
    DeviceState s;
    alert(s, "done", "a1");
    alert(s, "done", "a2");
    alert(s, "done", "a3");
    alert(s, "done", "a4");
    alert(s, "done", "a5");
    TEST_ASSERT_EQUAL(4, s.qlen);
    TEST_ASSERT_EQUAL_STRING("a2", s.current()->sid);
}

void test_ack_pops_first() {
    DeviceState s;
    alert(s, "done", "a1");
    alert(s, "done", "a2");
    s.ack();
    TEST_ASSERT_EQUAL(1, s.qlen);
    TEST_ASSERT_EQUAL_STRING("a2", s.current()->sid);
    s.ack();
    TEST_ASSERT_NULL(s.current());
    s.ack();  // vazio não quebra
    TEST_ASSERT_EQUAL(0, s.qlen);
}

void test_garbage_is_rejected() {
    DeviceState s;
    s.h5 = 5;
    TEST_ASSERT_FALSE(s.apply("lixo", 99));
    TEST_ASSERT_EQUAL(5, s.h5);
    TEST_ASSERT_EQUAL_UINT32(0, s.last_msg_ms);
}

void test_now_state_and_time() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"now\",\"state\":\"working\"}", 5));
    TEST_ASSERT_EQUAL_CHAR('w', s.now_state);
    s.apply("{\"t\":\"now\",\"state\":\"waiting\"}", 5);
    TEST_ASSERT_EQUAL_CHAR('a', s.now_state);
    s.apply("{\"t\":\"time\",\"epoch\":1764850000,\"tz\":-10800}", 7);
    TEST_ASSERT_EQUAL_INT64(1764850000, s.epoch_at_ms);
    TEST_ASSERT_EQUAL_UINT32(7, s.epoch_set_ms);
    TEST_ASSERT_EQUAL(-10800, s.tz);
}

void test_long_project_is_truncated_safely() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123\",\"sid\":\"123456789012\"}", 1));
    TEST_ASSERT_EQUAL(24, (int)strlen(s.current()->proj));
    TEST_ASSERT_EQUAL(8, (int)strlen(s.current()->sid));
}


// ---------- telas Sessões / Agora / Ritmo ----------
void test_sessions_capped_at_three_and_names_cut() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"sessions\",\"items\":["
        "{\"n\":\"Primeira sessao com nome longo\",\"s\":\"w\",\"ago\":5},"
        "{\"n\":\"B\",\"s\":\"a\",\"ago\":30},{\"n\":\"C\",\"s\":\"d\",\"ago\":600},"
        "{\"n\":\"D\",\"s\":\"i\",\"ago\":1},{\"n\":\"E\",\"s\":\"w\",\"ago\":1}]}", 1));
    TEST_ASSERT_EQUAL(3, s.nsess);
    TEST_ASSERT_EQUAL(18, (int)strlen(s.sess[0].n));
    TEST_ASSERT_EQUAL_CHAR('w', s.sess[0].s);
    TEST_ASSERT_EQUAL_CHAR('a', s.sess[1].s);
    TEST_ASSERT_EQUAL_INT32(600, s.sess[2].ago);
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"sessions\",\"items\":[]}", 2));
    TEST_ASSERT_EQUAL(0, s.nsess);
}

void test_now_with_and_without_new_fields() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"now\",\"state\":\"working\",\"n\":\"Firmware ESP32 com LCD e botao\",\"act\":\"Editando ui.cpp\",\"since\":42}", 1));
    TEST_ASSERT_EQUAL_CHAR('w', s.now_state);
    TEST_ASSERT_EQUAL(21, (int)strlen(s.now_name));
    TEST_ASSERT_EQUAL_STRING("Editando ui.cpp", s.now_act);
    TEST_ASSERT_EQUAL_INT32(42, s.now_since);
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"now\",\"state\":\"idle\"}", 2));  // formato antigo mantém os textos
    TEST_ASSERT_EQUAL_CHAR('i', s.now_state);
    TEST_ASSERT_EQUAL_STRING("Editando ui.cpp", s.now_act);
}

void test_pace_lines() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"pace\",\"l1\":\"5h: 22% (+9%/h)\",\"l2\":\"Bate 100% as 16:40 e mais texto\",\"l3\":\"Semana 18% sex 00h\"}", 1));
    TEST_ASSERT_EQUAL_STRING("5h: 22% (+9%/h)", s.pace[0]);
    TEST_ASSERT_EQUAL(21, (int)strlen(s.pace[1]));
    TEST_ASSERT_EQUAL_STRING("Semana 18% sex 00h", s.pace[2]);
}

// ---------- animações ----------
#include "anim.h"

void test_approach_moves_part_of_the_way_and_snaps() {
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 25.0f, approach(0.0f, 100.0f, 0.25f));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 50.0f, approach(49.8f, 50.0f, 0.25f));  // perto: encaixa
}

void test_spinner_cycles_every_150ms() {
    TEST_ASSERT_EQUAL_CHAR('|', spinner_char(0));
    TEST_ASSERT_EQUAL_CHAR('/', spinner_char(150));
    TEST_ASSERT_EQUAL_CHAR('-', spinner_char(300));
    TEST_ASSERT_EQUAL_CHAR('\\', spinner_char(450));
    TEST_ASSERT_EQUAL_CHAR('|', spinner_char(600));
}

void test_slide_offset_eases_from_128_to_0() {
    TEST_ASSERT_EQUAL(128, slide_offset(1000, 1000, 150));
    int mid = slide_offset(1075, 1000, 150);
    TEST_ASSERT_TRUE(mid > 0 && mid < 64);   // ease-out: já andou mais da metade
    TEST_ASSERT_EQUAL(0, slide_offset(1150, 1000, 150));
    TEST_ASSERT_EQUAL(0, slide_offset(5000, 1000, 150));
    TEST_ASSERT_EQUAL(0, slide_offset(5000, 0, 0));
}

void test_typed_chars() {
    TEST_ASSERT_EQUAL(0, typed_chars(100, 1000, 80, 10));
    TEST_ASSERT_EQUAL(1, typed_chars(1000, 1000, 80, 10));
    TEST_ASSERT_EQUAL(3, typed_chars(1200, 1000, 80, 10));
    TEST_ASSERT_EQUAL(10, typed_chars(9999, 1000, 80, 10));
}

void test_pc_connected() {
    DeviceState s;
    TEST_ASSERT_FALSE(pc_connected(s, 1000));          // nunca recebeu nada
    s.apply("{\"t\":\"time\",\"epoch\":1,\"tz\":0}", 1000);
    TEST_ASSERT_TRUE(pc_connected(s, 5000));
    TEST_ASSERT_FALSE(pc_connected(s, 1000 + 15001));  // > 15 s calado
}

void test_no_login_and_pace_warn_flags() {
    DeviceState s;
    s.apply("{\"t\":\"usage\",\"h5\":null,\"wk\":null,\"tok\":1,\"rst\":null,\"nl\":true}", 1);
    TEST_ASSERT_TRUE(s.no_login);
    s.apply("{\"t\":\"usage\",\"h5\":5,\"wk\":1,\"tok\":1,\"rst\":10}", 2);
    TEST_ASSERT_FALSE(s.no_login);
    s.apply("{\"t\":\"pace\",\"l1\":\"a\",\"l2\":\"b\",\"l3\":\"c\",\"warn\":true}", 3);
    TEST_ASSERT_TRUE(s.pace_warn);
    s.apply("{\"t\":\"pace\",\"l1\":\"a\",\"l2\":\"b\",\"l3\":\"c\"}", 4);
    TEST_ASSERT_FALSE(s.pace_warn);
}

// ---------- clique seguro e descanso (bonequinho dormindo) ----------
static DeviceState connected_state(uint32_t at) {
    DeviceState s;
    s.apply("{\"t\":\"time\",\"epoch\":1,\"tz\":0}", at);
    return s;
}

void test_alert_only_visible_after_boot_and_with_pc() {
    DeviceState s = connected_state(1000);
    TEST_ASSERT_FALSE(alert_visible(s, 1000, false));               // sem alerta
    s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"p\",\"sid\":\"a\"}", 1000);
    TEST_ASSERT_TRUE(alert_visible(s, 1100, false));
    TEST_ASSERT_FALSE(alert_visible(s, 1100, true));                // na entrada: não está na tela
    TEST_ASSERT_FALSE(alert_visible(s, 1000 + 20000, false));       // "sem conexão" por cima
}

void test_idle_sleeps_after_5_minutes_without_activity() {
    DeviceState s = connected_state(0);
    Idle idle;
    idle.touch(0);
    TEST_ASSERT_FALSE(idle.update(s, 299000));
    TEST_ASSERT_TRUE(idle.update(s, 300001));
    idle.touch(300100);                                             // clique acorda
    TEST_ASSERT_FALSE(idle.update(s, 300200));
}

void test_idle_stays_awake_while_claude_works_or_alert() {
    DeviceState s = connected_state(0);
    Idle idle;
    idle.touch(0);
    s.apply("{\"t\":\"now\",\"state\":\"working\"}", 0);
    TEST_ASSERT_FALSE(idle.update(s, 400000));                      // trabalhando: acordado
    s.apply("{\"t\":\"now\",\"state\":\"idle\"}", 400000);
    TEST_ASSERT_FALSE(idle.update(s, 400000 + 299000));             // conta 5 min a partir daí
    TEST_ASSERT_TRUE(idle.update(s, 400000 + 300001));
    s.apply("{\"t\":\"alert\",\"kind\":\"waiting\",\"proj\":\"p\",\"sid\":\"b\"}", 800000);
    TEST_ASSERT_FALSE(idle.update(s, 800000));                      // alerta acorda na hora
}

void test_idle_counts_sessions_working_or_waiting() {
    DeviceState s = connected_state(0);
    Idle idle;
    idle.touch(0);
    s.apply("{\"t\":\"sessions\",\"items\":[{\"n\":\"A\",\"s\":\"a\",\"ago\":1}]}", 0);
    TEST_ASSERT_FALSE(idle.update(s, 400000));
}

// ---------- configurações ----------
void test_settings_default_volume_on() {
    Settings s;
    TEST_ASSERT_TRUE(s.sound_on());
    TEST_ASSERT_EQUAL_STRING("Volume", setting_label(SET_VOLUME));
    TEST_ASSERT_EQUAL_STRING("volume", setting_key(SET_VOLUME));
    TEST_ASSERT_EQUAL(2, setting_options(SET_VOLUME));
    TEST_ASSERT_EQUAL_STRING("Ligado", setting_value_text(SET_VOLUME, 1));
    TEST_ASSERT_EQUAL_STRING("Desligado", setting_value_text(SET_VOLUME, 0));
}

void test_settings_sanitize_bad_memory() {
    TEST_ASSERT_EQUAL(0, setting_sanitize(SET_VOLUME, 0));
    TEST_ASSERT_EQUAL(1, setting_sanitize(SET_VOLUME, 1));
    TEST_ASSERT_EQUAL(1, setting_sanitize(SET_VOLUME, 7));   // estragado: padrão
    TEST_ASSERT_EQUAL(1, setting_sanitize(SET_VOLUME, -1));  // não gravado: padrão
}

void test_menu_hold_opens_click_moves_and_wraps() {
    SettingsMenu m;
    Settings s;
    TEST_ASSERT_FALSE(m.is_open());
    m.open(0);
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::List);
    TEST_ASSERT_EQUAL(0, m.cursor());
    for (uint8_t i = 1; i < SettingsMenu::ITEMS; i++) {
        m.click(i);
        TEST_ASSERT_EQUAL(i, m.cursor());
    }
    TEST_ASSERT_EQUAL(SettingsMenu::BACK, m.cursor());     // último = Voltar
    m.click(10);
    TEST_ASSERT_EQUAL(0, m.cursor());                      // volta pro topo
    (void)s;
}

void test_menu_edit_volume_and_confirm_saves() {
    SettingsMenu m;
    Settings s;
    m.open(0);
    TEST_ASSERT_TRUE(m.hold(s, 1) == SettingsMenu::Action::None);  // entra em Volume
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::Edit);
    TEST_ASSERT_EQUAL(1, m.draft());
    m.click(2);                                            // Ligado -> Desligado
    TEST_ASSERT_EQUAL(0, m.draft());
    TEST_ASSERT_TRUE(s.sound_on());                        // só vale depois de confirmar
    m.click(3);                                            // -> Ligado
    m.click(4);                                            // -> Desligado
    TEST_ASSERT_TRUE(m.hold(s, 5) == SettingsMenu::Action::Saved);
    TEST_ASSERT_FALSE(s.sound_on());
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::List);
    TEST_ASSERT_EQUAL(SET_VOLUME, m.cursor());             // cursor fica onde estava
}

void test_menu_back_item_exits() {
    SettingsMenu m;
    Settings s;
    m.open(0);
    while (m.cursor() != SettingsMenu::BACK) m.click(1);
    TEST_ASSERT_TRUE(m.hold(s, 2) == SettingsMenu::Action::Exit);
    TEST_ASSERT_FALSE(m.is_open());
    m.open(3);                                             // reabre no topo
    TEST_ASSERT_EQUAL(0, m.cursor());
}

void test_menu_closes_after_a_minute_without_saving() {
    SettingsMenu m;
    Settings s;
    m.open(0);
    m.hold(s, 1000);
    m.click(2000);                                         // escolheu Desligado, não confirmou
    TEST_ASSERT_FALSE(m.update(2000 + SettingsMenu::TIMEOUT_MS - 1));
    TEST_ASSERT_TRUE(m.update(2000 + SettingsMenu::TIMEOUT_MS + 1));
    TEST_ASSERT_FALSE(m.is_open());
    TEST_ASSERT_TRUE(s.sound_on());
    TEST_ASSERT_FALSE(m.update(999999));                   // fechado: nada a fazer
}

void test_list_first_visible_keeps_cursor_on_screen() {
    TEST_ASSERT_EQUAL(0, list_first_visible(0, 2, 3));     // cabe tudo
    TEST_ASSERT_EQUAL(0, list_first_visible(1, 2, 3));
    TEST_ASSERT_EQUAL(0, list_first_visible(2, 5, 3));
    TEST_ASSERT_EQUAL(1, list_first_visible(3, 5, 3));
    TEST_ASSERT_EQUAL(2, list_first_visible(4, 5, 3));
}

void test_settings_new_options_defaults_keep_old_behavior() {
    Settings s;
    TEST_ASSERT_TRUE(s.led_on());
    TEST_ASSERT_EQUAL(160, s.contrast());                  // Medio = o de antes
    TEST_ASSERT_EQUAL_STRING("Medio", setting_value_text(SET_BRILHO, s.v[SET_BRILHO]));
    TEST_ASSERT_EQUAL(3, SET_COUNT);  // gerais: Volume, Brilho, Luz (o resto é de cada app)
}

void test_settings_values_map_to_numbers() {
    Settings s;
    s.v[SET_BRILHO] = 0;
    TEST_ASSERT_TRUE(s.contrast() < 160);
    s.v[SET_BRILHO] = 2;
    TEST_ASSERT_EQUAL(255, s.contrast());
    s.v[SET_LUZ] = 0;
    TEST_ASSERT_FALSE(s.led_on());
    TEST_ASSERT_EQUAL(0, s.led_level());
    // Luz: Desligada / Fraca / Media / Forte, cada vez mais forte; Forte = o máximo
    TEST_ASSERT_EQUAL(4, setting_options(SET_LUZ));
    TEST_ASSERT_EQUAL_STRING("Fraca", setting_value_text(SET_LUZ, 1));
    uint8_t prev = 0;
    for (uint8_t i = 1; i < 4; i++) {
        s.v[SET_LUZ] = i;
        TEST_ASSERT_TRUE(s.led_on());
        TEST_ASSERT_TRUE(s.led_level() > prev);
        prev = s.led_level();
    }
    TEST_ASSERT_EQUAL(255, prev);
    TEST_ASSERT_EQUAL(1, Settings().v[SET_LUZ]);  // padrão (e quem tinha "Ligada" salvo) = Fraca
    // chaves de gravação: diferentes e curtas (NVS aceita até 15 letras)
    for (uint8_t i = 0; i < SET_COUNT; i++) {
        TEST_ASSERT_TRUE(strlen(setting_key(i)) > 0 && strlen(setting_key(i)) <= 15);
        for (uint8_t j = 0; j < i; j++) TEST_ASSERT_TRUE(strcmp(setting_key(i), setting_key(j)) != 0);
    }
}

void test_menu_extras_page_and_game() {
    SettingsMenu m;
    Settings s;
    m.open(0);
    TEST_ASSERT_EQUAL_STRING("Extras", m.item_label(SettingsMenu::EXTRAS));
    TEST_ASSERT_EQUAL_STRING("Voltar", m.item_label(SettingsMenu::BACK));
    TEST_ASSERT_TRUE(m.item_is_setting(SET_VOLUME));
    TEST_ASSERT_FALSE(m.item_is_setting(SettingsMenu::EXTRAS));
    while (m.cursor() != SettingsMenu::EXTRAS) m.click(1);
    TEST_ASSERT_TRUE(m.hold(s, 2) == SettingsMenu::Action::None);
    TEST_ASSERT_TRUE(m.page() == SettingsMenu::Page::Extras);
    TEST_ASSERT_EQUAL(0, m.cursor());
    TEST_ASSERT_EQUAL(SettingsMenu::EXTRA_ITEMS, m.item_count());
    TEST_ASSERT_FALSE(m.item_is_setting(0));
    TEST_ASSERT_TRUE(m.hold(s, 3) == SettingsMenu::Action::Game);  // abre o jogo
    TEST_ASSERT_TRUE(m.is_open());                                 // menu continua por baixo
    m.click(4);
    TEST_ASSERT_EQUAL(SettingsMenu::EXTRA_TUNES, m.cursor());
    TEST_ASSERT_EQUAL_STRING("Musiquinhas", m.item_label(SettingsMenu::EXTRA_TUNES));
    TEST_ASSERT_TRUE(m.hold(s, 4) == SettingsMenu::Action::Tunes);  // abre as musiquinhas
    m.click(5);
    TEST_ASSERT_EQUAL(SettingsMenu::EXTRA_BACK, m.cursor());
    m.click(5);
    TEST_ASSERT_EQUAL(0, m.cursor());                              // dá a volta
    m.click(6);
    m.click(6);
    TEST_ASSERT_TRUE(m.hold(s, 7) == SettingsMenu::Action::None);  // Voltar das Extras
    TEST_ASSERT_TRUE(m.page() == SettingsMenu::Page::Main);
    TEST_ASSERT_EQUAL(SettingsMenu::EXTRAS, m.cursor());           // volta em cima de Extras
    m.close();
    m.open(8);
    TEST_ASSERT_TRUE(m.page() == SettingsMenu::Page::Main);
}

// ---------- "pronto" some sozinho ----------
void test_done_timeout_counts_from_when_alert_reaches_front() {
    DeviceState s = connected_state(0);
    DoneTimeout d;
    TEST_ASSERT_FALSE(d.due(s, 0, 60000));
    s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"p\",\"sid\":\"a\"}", 1000);
    s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"q\",\"sid\":\"b\"}", 1000);
    TEST_ASSERT_FALSE(d.due(s, 1000, 60000));
    TEST_ASSERT_FALSE(d.due(s, 1000, 0));                  // 0 = nunca
    TEST_ASSERT_FALSE(d.due(s, 60999, 60000));
    TEST_ASSERT_TRUE(d.due(s, 61000, 60000));
    s.ack();                                               // tirou o primeiro
    TEST_ASSERT_FALSE(d.due(s, 61000, 60000));             // o segundo conta do zero
    TEST_ASSERT_TRUE(d.due(s, 121000, 60000));
}

void test_done_timeout_ignores_waiting_alerts() {
    DeviceState s = connected_state(0);
    DoneTimeout d;
    s.apply("{\"t\":\"alert\",\"kind\":\"waiting\",\"proj\":\"p\",\"sid\":\"a\"}", 0);
    TEST_ASSERT_FALSE(d.due(s, 0, 60000));
    TEST_ASSERT_FALSE(d.due(s, 999999, 60000));            // esperando você: só some com resposta
}

void test_idle_custom_time_and_never() {
    DeviceState s = connected_state(0);
    Idle idle;
    idle.touch(0);
    TEST_ASSERT_FALSE(idle.update(s, 59000, 60000));
    TEST_ASSERT_TRUE(idle.update(s, 60001, 60000));
    TEST_ASSERT_FALSE(idle.update(s, 99999999, 0));        // 0 = nunca dorme
}

// ---------- joguinho do pulo ----------
void test_game_starts_with_click_and_jumps() {
    Game g;
    g.reset(42);
    TEST_ASSERT_TRUE(g.state() == Game::State::Ready);
    g.step(500);
    TEST_ASSERT_EQUAL(0, g.score());                       // parado até clicar
    g.press();
    TEST_ASSERT_TRUE(g.state() == Game::State::Running);
    g.step(20);
    TEST_ASSERT_FALSE(g.on_ground());                      // o 1º clique já pula
    float peak = 0;
    for (int i = 0; i < 40; i++) {
        g.step(20);
        if (g.height() > peak) peak = g.height();
    }
    TEST_ASSERT_TRUE(peak > 25 && peak < 34);              // cabe na parte azul
    TEST_ASSERT_TRUE(g.on_ground());
    TEST_ASSERT_TRUE(g.score() > 0);
}

void test_game_no_double_jump_in_air() {
    Game g;
    g.reset(1);
    g.press();
    g.step(100);
    float h = g.height();
    g.press();                                             // no ar: ignora
    g.step(20);
    TEST_ASSERT_TRUE(g.height() < h + 5);
}

void test_game_hitting_obstacle_ends_and_restart_waits() {
    Game g;
    g.reset(7);
    g.press();
    for (int i = 0; i < 50; i++) g.step(20);               // aterrissa
    g.set_spawn_in(10000);
    g.add_obstacle(Game::HIT_X1 + 2, 8, 8, Game::Kind::Bug);
    for (int i = 0; i < 20 && g.state() == Game::State::Running; i++) g.step(20);
    TEST_ASSERT_TRUE(g.state() == Game::State::Over);
    uint32_t sc = g.score();
    g.step(100);
    TEST_ASSERT_EQUAL(sc, g.score());                      // parado depois de perder
    g.press();                                             // cedo demais: ignora
    TEST_ASSERT_TRUE(g.state() == Game::State::Over);
    g.step(Game::RESTART_MS);
    g.press();
    TEST_ASSERT_TRUE(g.state() == Game::State::Running);
    TEST_ASSERT_EQUAL(0, g.obstacle_count());
}

void test_game_jump_clears_obstacle() {
    Game g;
    g.reset(7);
    g.press();
    for (int i = 0; i < 50; i++) g.step(20);
    g.set_spawn_in(10000);
    g.add_obstacle(Game::HIT_X1 + 15, 8, 10, Game::Kind::Erro);  // obstáculo mais alto
    g.press();                                             // pula na hora certa
    for (int i = 0; i < 60; i++) g.step(20);
    TEST_ASSERT_TRUE(g.state() == Game::State::Running);
}

void test_game_spawns_and_speeds_up() {
    Game g;
    g.reset(3);
    g.press();
    float v0 = g.speed();
    bool seen = false;
    // corre sem pular nunca: uma hora bate, mas antes aparece obstáculo
    for (int i = 0; i < 2000 && g.state() == Game::State::Running; i++) {
        g.step(20);
        if (g.obstacle_count()) seen = true;
    }
    TEST_ASSERT_TRUE(seen);
    TEST_ASSERT_TRUE(g.state() == Game::State::Over);
    Game f;
    f.reset(3);
    f.press();
    for (int i = 0; i < 3000; i++) {                       // sempre pulando: anda bastante
        if (f.on_ground()) f.press();
        f.step(20);
        f.set_spawn_in(10000);
    }
    TEST_ASSERT_TRUE(f.speed() > v0);
    TEST_ASSERT_TRUE(f.speed() <= Game::SPEED_MAX);
}

// Dá pra jogar: um "jogador" simples que pula quando o obstáculo chega perto
// sobrevive 2 minutos em várias partidas (nenhum obstáculo impossível).
void test_game_is_beatable() {
    for (uint32_t seed = 1; seed <= 20; seed++) {
        Game g;
        g.reset(seed * 2654435761u);
        g.press();
        for (int i = 0; i < 6000 && g.state() == Game::State::Running; i++) {
            if (g.on_ground()) {
                for (uint8_t k = 0; k < g.obstacle_count(); k++) {
                    float gap = g.obstacle(k).x - Game::HIT_X1;
                    if (gap > 0 && gap < g.speed() * 60) { g.press(); break; }
                }
            }
            g.step(20);
        }
        TEST_ASSERT_TRUE_MESSAGE(g.state() == Game::State::Running, "partida impossivel");
    }
}

// Título grande demais na faixa de cima: anda pro lado (letreiro) e volta.
void test_marquee_offset() {
    TEST_ASSERT_EQUAL(0, marquee_offset(5000, 50, 80));    // cabe: parado
    int over = 100 - 60;                                    // sobra 40 px
    TEST_ASSERT_EQUAL(0, marquee_offset(0, 100, 60));       // começa parado no início
    TEST_ASSERT_EQUAL(0, marquee_offset(MARQUEE_PAUSE_MS - 1, 100, 60));
    uint32_t walk = (uint32_t)over * MARQUEE_MS_PER_PX;
    int mid = marquee_offset(MARQUEE_PAUSE_MS + walk / 2, 100, 60);
    TEST_ASSERT_TRUE(mid > 10 && mid < 30);                 // no meio do caminho
    TEST_ASSERT_EQUAL(over, marquee_offset(MARQUEE_PAUSE_MS + walk, 100, 60));      // fim
    TEST_ASSERT_EQUAL(over, marquee_offset(2 * MARQUEE_PAUSE_MS + walk - 1, 100, 60));  // espera no fim
    uint32_t period = 2 * MARQUEE_PAUSE_MS + walk;
    TEST_ASSERT_EQUAL(0, marquee_offset(period, 100, 60));  // recomeça do início
}

// ---------- LED do limite ----------
void test_limit_color_bands() {
    uint8_t r, g, b;
    limit_color(-1, -1, r, g, b);                          // sem número: azul
    TEST_ASSERT_TRUE(b > 0 && r == 0 && g == 0);
    limit_color(40, 74, r, g, b);                          // tranquilo: azul
    TEST_ASSERT_TRUE(b > 0 && r == 0 && g == 0);
    limit_color(75, 10, r, g, b);                          // perto: amarelo (sem azul)
    TEST_ASSERT_TRUE(r > 0 && g > 0 && b == 0);
    limit_color(10, 89, r, g, b);                          // o maior dos dois manda
    TEST_ASSERT_TRUE(r > 0 && g > 0 && b == 0);
    limit_color(90, 10, r, g, b);                          // no limite: vermelho
    TEST_ASSERT_TRUE(r > 0 && g == 0 && b == 0);
    limit_color(-1, 100, r, g, b);
    TEST_ASSERT_TRUE(r > 0 && g == 0 && b == 0);
}

// ---------- renovou / contas vindas do PC ----------
void test_renew_and_accounts_messages() {
    DeviceState s;
    TEST_ASSERT_EQUAL(0, s.renew_count);
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"renew\",\"w\":\"5h\"}", 1));
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"renew\",\"w\":\"wk\"}", 2));
    TEST_ASSERT_EQUAL(2, s.renew_count);
    TEST_ASSERT_EQUAL(0, s.nacct);
    TEST_ASSERT_EQUAL(-1, s.acct_active);
    s.apply("{\"t\":\"accts\",\"items\":[{\"id\":\"1\",\"n\":\"ana\"},{\"id\":\"2\",\"n\":\"um.nome.bem.comprido\"}],\"a\":\"2\"}", 3);
    TEST_ASSERT_EQUAL(2, s.nacct);
    TEST_ASSERT_EQUAL(1, s.acct_active);
    TEST_ASSERT_EQUAL_STRING("ana", s.acct[0].n);
    TEST_ASSERT_EQUAL_STRING("2", s.acct[1].id);
    TEST_ASSERT_EQUAL_STRING("um.nome.bem.", s.acct[1].n);    // corta em 12
    s.apply("{\"t\":\"accts\",\"items\":[{\"id\":\"1\",\"n\":\"ana\"}],\"a\":null}", 4);
    TEST_ASSERT_EQUAL(1, s.nacct);
    TEST_ASSERT_EQUAL(-1, s.acct_active);                  // desconectada
}

void test_menu_account_item() {
    SettingsMenu m;
    Settings s;
    m.open(0);
    TEST_ASSERT_EQUAL_STRING("Conta", m.item_label(SettingsMenu::ACCOUNT));
    TEST_ASSERT_FALSE(m.item_is_setting(SettingsMenu::ACCOUNT));
    while (m.cursor() != SettingsMenu::ACCOUNT) m.click(1);
    m.set_accounts(0, -1);
    TEST_ASSERT_TRUE(m.hold(s, 2) == SettingsMenu::Action::None);  // sem contas: não entra
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::List);
    m.set_accounts(3, 1);
    m.hold(s, 3);
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::Edit);
    TEST_ASSERT_EQUAL(1, m.draft());                       // começa na ativa
    m.click(4);
    TEST_ASSERT_EQUAL(2, m.draft());
    m.click(5);
    TEST_ASSERT_EQUAL(0, m.draft());                       // dá a volta
    Settings before = s;
    TEST_ASSERT_TRUE(m.hold(s, 6) == SettingsMenu::Action::Account);
    TEST_ASSERT_EQUAL(0, m.draft());                       // conta escolhida
    TEST_ASSERT_EQUAL_MEMORY(before.v, s.v, SET_COUNT);    // não mexe nas opções
    TEST_ASSERT_TRUE(m.mode() == SettingsMenu::Mode::List);
    m.set_accounts(2, -1);                                 // nenhuma ativa: começa na 1ª
    m.hold(s, 7);
    TEST_ASSERT_EQUAL(0, m.draft());
}

// ---------- menu de apps ----------
void test_launcher_starts_closed_on_first_app() {
    AppLauncher l(2);
    TEST_ASSERT_FALSE(l.is_open());
    TEST_ASSERT_EQUAL_UINT8(0, l.current());
    TEST_ASSERT_EQUAL_UINT8(2, l.count());
}

void test_launcher_click_goes_to_next_and_wraps() {
    AppLauncher l(3);
    l.click(100);
    TEST_ASSERT_EQUAL_UINT8(1, l.current());
    TEST_ASSERT_EQUAL_UINT8(0, l.previous());
    l.click(200);
    l.click(300);
    TEST_ASSERT_EQUAL_UINT8(0, l.current());  // depois do último volta ao primeiro
    TEST_ASSERT_EQUAL_UINT8(2, l.previous());
}

void test_launcher_hold_opens_and_close_returns_to_same_app() {
    AppLauncher l(2);
    l.click(0);
    l.hold(10);
    TEST_ASSERT_TRUE(l.is_open());
    l.click(20);  // app aberto: clique é do app, o menu não anda
    TEST_ASSERT_EQUAL_UINT8(1, l.current());
    l.close(30);
    TEST_ASSERT_FALSE(l.is_open());
    TEST_ASSERT_EQUAL_UINT8(1, l.current());
}

void test_launcher_icon_slides_in_from_right() {
    AppLauncher l(2);
    int x;
    TEST_ASSERT_TRUE(l.icon_x(0, 0, 48, x));  // parado: só o atual, no meio
    TEST_ASSERT_EQUAL_INT(48, x);
    TEST_ASSERT_FALSE(l.icon_x(1, 0, 48, x));
    l.click(1000);
    TEST_ASSERT_TRUE(l.icon_x(1, 1000, 48, x));  // novo começa fora da tela à direita
    TEST_ASSERT_EQUAL_INT(48 + 128, x);
    TEST_ASSERT_TRUE(l.icon_x(0, 1000, 48, x));  // antigo ainda no meio
    TEST_ASSERT_EQUAL_INT(48, x);
    TEST_ASSERT_TRUE(l.icon_x(0, 1100, 48, x));  // no meio do caminho os dois andam juntos
    int xn;
    l.icon_x(1, 1100, 48, xn);
    TEST_ASSERT_EQUAL_INT(128, xn - x);
    TEST_ASSERT_TRUE(l.icon_x(1, 1000 + AppLauncher::SLIDE_MS, 48, x));
    TEST_ASSERT_EQUAL_INT(48, x);
    TEST_ASSERT_FALSE(l.icon_x(0, 1000 + AppLauncher::SLIDE_MS, 48, x));
}

void test_launcher_close_slides_menu_back_from_left() {
    AppLauncher l(2);
    l.hold(0);
    l.close(500);
    int x;
    TEST_ASSERT_TRUE(l.icon_x(0, 500, 48, x));
    TEST_ASSERT_EQUAL_INT(48 - 128, x);
    TEST_ASSERT_FALSE(l.icon_x(1, 500, 48, x));  // na volta só o app que estava aberto
    l.icon_x(0, 500 + AppLauncher::SLIDE_MS, 48, x);
    TEST_ASSERT_EQUAL_INT(48, x);
}

void test_launcher_single_app_click_does_not_slide() {
    AppLauncher l(1);
    l.click(0);
    TEST_ASSERT_EQUAL_UINT8(0, l.current());
    int x;
    l.icon_x(0, 0, 48, x);
    TEST_ASSERT_EQUAL_INT(48, x);
}


// ---------- CS2 ----------
void test_cs2_parse() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"cs2\",\"ph\":\"l\",\"hp\":87,\"ar\":100,\"hm\":true,\"$\":2350,"
                             "\"k\":2,\"hs\":1,\"fl\":0,\"bn\":0,\"ct\":3,\"tt\":1,\"tm\":\"C\",\"b\":\"-\"}", 1000));
    TEST_ASSERT_EQUAL('l', s.cs2.ph);
    TEST_ASSERT_EQUAL(87, s.cs2.hp);
    TEST_ASSERT_TRUE(s.cs2.hm);
    TEST_ASSERT_EQUAL(2350, s.cs2.money);
    TEST_ASSERT_EQUAL(2, s.cs2.k);
    TEST_ASSERT_EQUAL(3, s.cs2.ct);
    TEST_ASSERT_EQUAL('C', s.cs2.tm);
    TEST_ASSERT_TRUE(cs2_active(s.cs2, 1000 + 14000));
    TEST_ASSERT_FALSE(cs2_active(s.cs2, 1000 + 16000));
}

void test_cs2_bomb_left_not_reset_by_repeat() {
    DeviceState s;
    s.apply("{\"t\":\"cs2\",\"ph\":\"l\",\"b\":\"p\",\"left\":39800}", 1000);
    TEST_ASSERT_EQUAL_UINT32(39800, cs2_bomb_left_ms(s.cs2, 1000));
    uint16_t seq = s.cs2.bomb_seq;
    s.apply("{\"t\":\"cs2\",\"ph\":\"l\",\"b\":\"p\",\"left\":30000}", 6000);  // repetição atrasada
    TEST_ASSERT_EQUAL_UINT32(34800, cs2_bomb_left_ms(s.cs2, 6000));
    TEST_ASSERT_EQUAL(seq, s.cs2.bomb_seq);
    TEST_ASSERT_EQUAL(Cs2Overlay::Planted, cs2_overlay(s.cs2, 6000));
}

void test_cs2_bomb_defused_and_exploded_overlays() {
    DeviceState s;
    s.apply("{\"t\":\"cs2\",\"b\":\"p\",\"left\":40000}", 0);
    s.apply("{\"t\":\"cs2\",\"b\":\"d\"}", 10000);
    TEST_ASSERT_EQUAL(Cs2Overlay::Defused, cs2_overlay(s.cs2, 12000));
    TEST_ASSERT_EQUAL(Cs2Overlay::None, cs2_overlay(s.cs2, 13500));
    TEST_ASSERT_EQUAL_UINT32(0, cs2_bomb_left_ms(s.cs2, 12000));
    s.apply("{\"t\":\"cs2\",\"b\":\"p\",\"left\":40000}", 20000);
    TEST_ASSERT_EQUAL(2, s.cs2.bomb_seq);
    s.apply("{\"t\":\"cs2\",\"b\":\"e\"}", 60000);
    TEST_ASSERT_EQUAL(Cs2Overlay::Exploded, cs2_overlay(s.cs2, 61000));
    TEST_ASSERT_EQUAL(Cs2Overlay::None, cs2_overlay(s.cs2, 62500));
}

void test_cs2_bomb_zero_without_news_goes_away() {
    DeviceState s;
    s.apply("{\"t\":\"cs2\",\"b\":\"p\",\"left\":1000}", 0);
    TEST_ASSERT_EQUAL(Cs2Overlay::Planted, cs2_overlay(s.cs2, 2000));
    TEST_ASSERT_EQUAL(Cs2Overlay::None, cs2_overlay(s.cs2, 4500));
}

void test_cs2_beep_period_speeds_up() {
    TEST_ASSERT_EQUAL_UINT32(1000, cs2_beep_period_ms(40000));
    TEST_ASSERT_EQUAL_UINT32(1000, cs2_beep_period_ms(90000));
    TEST_ASSERT_EQUAL_UINT32(150, cs2_beep_period_ms(0));
    TEST_ASSERT_TRUE(cs2_beep_period_ms(10000) < cs2_beep_period_ms(20000));
}

void test_apps_message_sets_bits() {
    DeviceState s;
    TEST_ASSERT_EQUAL(0, s.apps_on);
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"apps\",\"on\":[\"cs2\"]}", 0));
    TEST_ASSERT_EQUAL(APP_BIT_CS2, s.apps_on);
    s.apply("{\"t\":\"apps\",\"on\":[]}", 0);
    TEST_ASSERT_EQUAL(0, s.apps_on);
}

void test_visible_apps_skip_disabled() {
    const uint8_t bits[] = {0, APP_BIT_CS2, 0};  // Claude, CS2, Configurações
    uint8_t out[3];
    TEST_ASSERT_EQUAL(2, visible_apps(bits, 3, 0, out));
    TEST_ASSERT_EQUAL(0, out[0]);
    TEST_ASSERT_EQUAL(2, out[1]);
    TEST_ASSERT_EQUAL(3, visible_apps(bits, 3, APP_BIT_CS2, out));
    TEST_ASSERT_EQUAL(1, out[1]);
}

void test_launcher_set_apps_keeps_or_closes() {
    AppLauncher l(3);
    l.click(0);
    l.click(0);           // no 3º
    l.hold(0);
    l.set_apps(2, 1);     // um app saiu antes dele: ele agora é o 2º, continua aberto
    TEST_ASSERT_TRUE(l.is_open());
    TEST_ASSERT_EQUAL(1, l.current());
    l.set_apps(2, -1);    // o app aberto saiu
    TEST_ASSERT_FALSE(l.is_open());
    TEST_ASSERT_EQUAL(0, l.current());
}

void test_cs2_round_clock() {
    DeviceState s;
    char buf[12];
    s.apply("{\"t\":\"cs2\",\"ph\":\"l\"}", 0);
    cs2_round_clock(s.cs2, 0, buf, sizeof buf);
    TEST_ASSERT_EQUAL_STRING("--:--", buf);
    s.apply("{\"t\":\"cs2\",\"ph\":\"f\",\"rt\":20000}", 1000);
    cs2_round_clock(s.cs2, 1000, buf, sizeof buf);
    TEST_ASSERT_EQUAL_STRING("~0:20", buf);
    s.apply("{\"t\":\"cs2\",\"ph\":\"f\",\"rt\":14500}", 6000);  // repetição com 0,5 s de atraso
    cs2_round_clock(s.cs2, 6000, buf, sizeof buf);
    TEST_ASSERT_EQUAL_STRING("~0:15", buf);
    s.apply("{\"t\":\"cs2\",\"ph\":\"l\",\"rt\":83400,\"rx\":true}", 7000);
    cs2_round_clock(s.cs2, 7000, buf, sizeof buf);
    TEST_ASSERT_EQUAL_STRING("1:24", buf);
    cs2_round_clock(s.cs2, 7000 + 90000, buf, sizeof buf);
    TEST_ASSERT_EQUAL_STRING("0:00", buf);
}

// ---------- música ----------
void test_multiclick_counts_after_window() {
    MultiClick m;
    TEST_ASSERT_EQUAL(0, m.click(1000));
    TEST_ASSERT_TRUE(m.pending());
    TEST_ASSERT_EQUAL(0, m.update(1000 + MultiClick::WINDOW_MS - 1));
    TEST_ASSERT_EQUAL(1, m.update(1000 + MultiClick::WINDOW_MS));
    TEST_ASSERT_FALSE(m.pending());
    TEST_ASSERT_EQUAL(0, m.update(5000));  // já entregou
}

void test_multiclick_double_and_window_restarts() {
    MultiClick m;
    m.click(0);
    TEST_ASSERT_EQUAL(0, m.update(250));
    m.click(250);                            // 2º clique: a janela recomeça
    TEST_ASSERT_EQUAL(0, m.update(250 + MultiClick::WINDOW_MS - 1));
    TEST_ASSERT_EQUAL(2, m.update(250 + MultiClick::WINDOW_MS));
}

void test_multiclick_triple_fires_right_away() {
    MultiClick m;
    m.click(0);
    m.click(200);
    TEST_ASSERT_EQUAL(3, m.click(400));      // não espera a janela
    TEST_ASSERT_FALSE(m.pending());
    TEST_ASSERT_EQUAL(0, m.update(2000));
}

void test_multiclick_reset_drops_pending() {
    MultiClick m;
    m.click(0);
    m.reset();                               // segurou: sai sem mandar comando
    TEST_ASSERT_EQUAL(0, m.update(1000));
}

void test_music_cmd_mapping() {
    TEST_ASSERT_TRUE(music_cmd_for(1) == MusicCmd::Toggle);
    TEST_ASSERT_TRUE(music_cmd_for(2) == MusicCmd::Next);
    TEST_ASSERT_TRUE(music_cmd_for(3) == MusicCmd::Prev);
    TEST_ASSERT_TRUE(music_cmd_for(0) == MusicCmd::None);
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"media\",\"a\":\"toggle\"}", music_cmd_line(MusicCmd::Toggle));
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"media\",\"a\":\"next\"}", music_cmd_line(MusicCmd::Next));
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"media\",\"a\":\"prev\"}", music_cmd_line(MusicCmd::Prev));
    TEST_ASSERT_NULL(music_cmd_line(MusicCmd::None));
}

void test_music_message_and_position() {
    DeviceState s;
    TEST_ASSERT_FALSE(music_active(s.music, 0));
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"music\",\"ti\":\"Song\",\"ar\":\"Band\",\"p\":true,"
                             "\"pos\":10,\"dur\":200}", 1000));
    TEST_ASSERT_TRUE(music_active(s.music, 1000));
    TEST_ASSERT_TRUE(s.music.has_track);
    TEST_ASSERT_EQUAL_STRING("Song", s.music.title);
    TEST_ASSERT_EQUAL_STRING("Band", s.music.artist);
    TEST_ASSERT_EQUAL(15000, music_pos_ms(s.music, 6000));    // anda tocando
    TEST_ASSERT_EQUAL(200000, music_pos_ms(s.music, 900000)); // para no fim
    s.apply("{\"t\":\"music\",\"ti\":\"Song\",\"ar\":\"Band\",\"p\":false,\"pos\":30,\"dur\":200}", 7000);
    TEST_ASSERT_EQUAL(30000, music_pos_ms(s.music, 9000));    // pausado: parado
    s.apply("{\"t\":\"music\"}", 8000);
    TEST_ASSERT_FALSE(s.music.has_track);
    TEST_ASSERT_TRUE(music_active(s.music, 8000));
    TEST_ASSERT_FALSE(music_active(s.music, 8000 + Music::STALE_MS + 1));
}

void test_music_track_change_time() {
    Music m;
    m.apply("A", "x", true, 0, 100, 1000);
    TEST_ASSERT_EQUAL(1000, m.track_changed_ms);
    m.apply("A", "x", true, 1, 100, 2000);    // mesma música
    TEST_ASSERT_EQUAL(1000, m.track_changed_ms);
    m.apply("B", "x", true, 0, 100, 3000);
    TEST_ASSERT_EQUAL(3000, m.track_changed_ms);
}

void test_music_long_text_is_cut() {
    Music m;
    char big[100];
    memset(big, 'a', sizeof big - 1);
    big[sizeof big - 1] = '\0';
    m.apply(big, big, false, 0, 0, 0);
    TEST_ASSERT_EQUAL(sizeof m.title - 1, strlen(m.title));
    TEST_ASSERT_EQUAL(sizeof m.artist - 1, strlen(m.artist));
    TEST_ASSERT_EQUAL(0, music_pos_ms(m, 5000));               // sem duração
}

void test_music_time_text() {
    char b[8];
    music_time(0, b, sizeof b);
    TEST_ASSERT_EQUAL_STRING("0:00", b);
    music_time(83999, b, sizeof b);
    TEST_ASSERT_EQUAL_STRING("1:23", b);
    music_time(3725000, b, sizeof b);
    TEST_ASSERT_EQUAL_STRING("62:05", b);
}

void test_apps_message_music_bit() {
    DeviceState s;
    s.apply("{\"t\":\"apps\",\"on\":[\"cs2\",\"music\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_CS2 | APP_BIT_MUSIC, s.apps_on);
    s.apply("{\"t\":\"apps\",\"on\":[\"music\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_MUSIC, s.apps_on);
}

// ---------- segurar mais (ajustes do app) ----------
void test_button_very_long_after_long() {
    Button b;
    int longs = 0, very = 0;
    for (uint32_t t = 0; t <= 4000; t += 10) {
        ButtonEvent e = b.update(t, true);
        if (e == ButtonEvent::Long) {
            longs++;
            TEST_ASSERT_EQUAL(0, very);  // primeiro o Long
        }
        if (e == ButtonEvent::VeryLong) very++;
    }
    TEST_ASSERT_EQUAL(1, longs);
    TEST_ASSERT_EQUAL(1, very);
    TEST_ASSERT_TRUE(b.held_ms(4000) >= Button::VERY_LONG_MS);
    TEST_ASSERT_TRUE(b.update(4010, false) == ButtonEvent::None);  // soltou: nada
    for (uint32_t t = 4020; t < 4100; t += 10) b.update(t, false);
    TEST_ASSERT_EQUAL(0, b.held_ms(4100));
}

// ---------- ajustes de cada app ----------
void test_app_prefs_defaults() {
    prefs_reset_all();
    TEST_ASSERT_EQUAL(5UL * 60 * 1000, prefs_sleep_ms(PREFS_CLAUDE));  // como era
    TEST_ASSERT_EQUAL(0, prefs_sleep_ms(PREFS_CS2));                   // CS2: nunca dorme
    TEST_ASSERT_EQUAL(0, claude_done_timeout_ms());                    // "pronto" não some
    TEST_ASSERT_TRUE(claude_led_outside());                            // fora do app: só LED
    TEST_ASSERT_TRUE(cs2_bomb_beep_on());
    TEST_ASSERT_TRUE(music_screen_on_playing());
    TEST_ASSERT_EQUAL(5UL * 60 * 1000, prefs_sleep_ms(PREFS_MUSIC));
}

void test_app_prefs_values_and_keys() {
    prefs_reset_all();
    int i = prefs_find(PREFS_CLAUDE, "descanso");
    TEST_ASSERT_TRUE(i >= 0);
    PREFS_CLAUDE.v[i] = 0;
    TEST_ASSERT_EQUAL(60000, prefs_sleep_ms(PREFS_CLAUDE));
    PREFS_CLAUDE.v[prefs_find(PREFS_CLAUDE, "pronto")] = 1;
    TEST_ASSERT_EQUAL(60000, claude_done_timeout_ms());
    PREFS_CLAUDE.v[prefs_find(PREFS_CLAUDE, "fora")] = 1;
    TEST_ASSERT_FALSE(claude_led_outside());
    PREFS_CS2.v[prefs_find(PREFS_CS2, "bip")] = 0;
    TEST_ASSERT_FALSE(cs2_bomb_beep_on());
    TEST_ASSERT_EQUAL(-1, prefs_find(PREFS_CS2, "nada"));
    // chaves da memória: "<app>_<opção>", até 15 letras e diferentes entre si
    const AppPrefs* all[] = {&PREFS_CLAUDE, &PREFS_CS2, &PREFS_MUSIC};
    char a[20], b[20];
    for (const AppPrefs* p : all) {
        for (uint8_t k = 0; k < p->n; k++) {
            prefs_nvs_key(*p, k, a, sizeof a);
            TEST_ASSERT_TRUE(strlen(a) > 0 && strlen(a) <= 15);
            for (const AppPrefs* q : all) {
                for (uint8_t m = 0; m < q->n; m++) {
                    if (p == q && m == k) continue;
                    prefs_nvs_key(*q, m, b, sizeof b);
                    TEST_ASSERT_TRUE(strcmp(a, b) != 0);
                }
            }
        }
    }
    prefs_nvs_key(PREFS_CLAUDE, 0, a, sizeof a);
    TEST_ASSERT_EQUAL_STRING("cl_descanso", a);
    prefs_reset_all();
}

void test_app_prefs_sanitize() {
    TEST_ASSERT_EQUAL(0, prefs_sanitize(PREFS_CS2, 0, 0));
    uint8_t def = PREFS_CS2.defs[0].def;
    TEST_ASSERT_EQUAL(def, prefs_sanitize(PREFS_CS2, 0, 99));
    TEST_ASSERT_EQUAL(def, prefs_sanitize(PREFS_CS2, 0, -1));
}

void test_prefs_menu_edit_save_and_back() {
    prefs_reset_all();
    PrefsMenu m;
    TEST_ASSERT_FALSE(m.is_open());
    m.open(PREFS_CS2, 0);
    TEST_ASSERT_EQUAL(PREFS_CS2.n + 1, m.item_count());       // opções + Voltar
    TEST_ASSERT_EQUAL_STRING("Descanso", m.item_label(0));
    TEST_ASSERT_EQUAL_STRING("Nunca", m.item_value(0));
    TEST_ASSERT_EQUAL_STRING("Voltar", m.item_label(PREFS_CS2.n));
    TEST_ASSERT_NULL(m.item_value(PREFS_CS2.n));
    TEST_ASSERT_TRUE(m.hold(1) == PrefsMenu::Action::None);    // entra em Descanso
    TEST_ASSERT_TRUE(m.editing());
    m.click(2);                                                // Nunca -> 1 min (dá a volta)
    TEST_ASSERT_EQUAL_STRING("1 min", m.item_value(0));        // mostra o rascunho
    TEST_ASSERT_EQUAL(0, prefs_sleep_ms(PREFS_CS2));           // ainda não gravou
    TEST_ASSERT_TRUE(m.hold(3) == PrefsMenu::Action::Saved);
    TEST_ASSERT_EQUAL(60000, prefs_sleep_ms(PREFS_CS2));
    TEST_ASSERT_FALSE(m.editing());
    while (m.cursor() != PREFS_CS2.n) m.click(4);
    TEST_ASSERT_TRUE(m.hold(5) == PrefsMenu::Action::Exit);
    TEST_ASSERT_FALSE(m.is_open());
    prefs_reset_all();
}

void test_prefs_menu_times_out_without_saving() {
    prefs_reset_all();
    PrefsMenu m;
    m.open(PREFS_CLAUDE, 0);
    m.hold(10);
    m.click(20);
    TEST_ASSERT_FALSE(m.update(20 + PrefsMenu::TIMEOUT_MS));
    TEST_ASSERT_TRUE(m.update(21 + PrefsMenu::TIMEOUT_MS));
    TEST_ASSERT_FALSE(m.is_open());
    TEST_ASSERT_EQUAL(5UL * 60 * 1000, prefs_sleep_ms(PREFS_CLAUDE));
}

void test_idle_ignores_claude_outside_its_app() {
    DeviceState s = connected_state(0);
    Idle idle;
    idle.touch(0);
    s.apply("{\"t\":\"now\",\"state\":\"working\"}", 0);
    s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"p\",\"sid\":\"a\"}", 0);
    TEST_ASSERT_TRUE(idle.update(s, 400000, 300000, false));  // em outro app: o Claude não acorda
    TEST_ASSERT_FALSE(idle.update(s, 400000, 300000, true));
}

// ---------- Monitor do PC ----------

void test_mon_parse_full() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"mon\",\"c\":38,\"r\":79,\"ru\":253,\"rt\":32,\"g\":50,"
                             "\"gt\":55,\"ct\":64,\"vu\":5419,\"vt\":12288,\"gp\":71,\"gc\":1965,"
                             "\"gf\":35,\"gn\":\"RTX 3060\"}", 1000));
    const PcMon& m = s.mon;
    TEST_ASSERT_TRUE(mon_active(m, 1000));
    TEST_ASSERT_EQUAL(38, m.cpu);
    TEST_ASSERT_EQUAL(79, m.ram);
    TEST_ASSERT_EQUAL(50, m.gpu);
    TEST_ASSERT_EQUAL(64, m.cpu_t);
    TEST_ASSERT_EQUAL(55, m.gpu_t);
    TEST_ASSERT_EQUAL(253, m.ram_used10);
    TEST_ASSERT_EQUAL(32, m.ram_total);
    TEST_ASSERT_EQUAL(5419, m.vram_used);
    TEST_ASSERT_EQUAL(12288, m.vram_total);
    TEST_ASSERT_EQUAL(71, m.gpu_w);
    TEST_ASSERT_EQUAL(1965, m.gpu_mhz);
    TEST_ASSERT_EQUAL(35, m.gpu_fan);
    TEST_ASSERT_EQUAL_STRING("RTX 3060", m.gpu_name);
    TEST_ASSERT_EQUAL(1000u, s.last_msg_ms);
}

void test_mon_missing_fields_are_unknown() {
    DeviceState s;
    s.apply("{\"t\":\"mon\",\"c\":12,\"r\":40}", 0);
    TEST_ASSERT_EQUAL(12, s.mon.cpu);
    TEST_ASSERT_EQUAL(-1, s.mon.gpu);
    TEST_ASSERT_EQUAL(-1, s.mon.cpu_t);
    TEST_ASSERT_EQUAL(-1, s.mon.gpu_t);
    TEST_ASSERT_EQUAL(-1, s.mon.vram_total);
    TEST_ASSERT_EQUAL_STRING("", s.mon.gpu_name);
    TEST_ASSERT_EQUAL(PcMon::NONE, s.mon.hist(true, 0));
    TEST_ASSERT_EQUAL(12, s.mon.hist(false, 0));
}

void test_mon_stale_after_silence() {
    PcMon m;
    TEST_ASSERT_FALSE(mon_active(m, 0));
    m.apply(1, 1, 1, -1, -1, -1, -1, -1, -1, -1, -1, -1, "", 1000);
    TEST_ASSERT_TRUE(mon_active(m, 1000 + PcMon::STALE_MS));
    TEST_ASSERT_FALSE(mon_active(m, 1001 + PcMon::STALE_MS));
}

void test_mon_history_keeps_last_60_in_order() {
    PcMon m;
    for (int i = 0; i < 70; i++)
        m.apply(i, 0, 100 - i, -1, -1, -1, -1, -1, -1, -1, -1, -1, "", (uint32_t)i * 1000);
    TEST_ASSERT_EQUAL(PcMon::HIST, m.hist_n);
    TEST_ASSERT_EQUAL(10, m.hist(false, 0));   // a mais antiga que sobrou
    TEST_ASSERT_EQUAL(69, m.hist(false, PcMon::HIST - 1));
    TEST_ASSERT_EQUAL(31, m.hist(true, PcMon::HIST - 1));
    TEST_ASSERT_EQUAL(PcMon::NONE, m.hist(false, PcMon::HIST));
}

void test_mon_history_clamps_over_100() {
    PcMon m;
    m.apply(130, 0, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, "", 0);
    TEST_ASSERT_EQUAL(100, m.hist(false, 0));
}

void test_mon_hot_thresholds_and_unknown() {
    PcMon m;
    TEST_ASSERT_FALSE(mon_cpu_hot(m));  // -1 = não sabe: nunca "quente"
    TEST_ASSERT_FALSE(mon_gpu_hot(m));
    m.cpu_t = PcMon::CPU_HOT - 1;
    m.gpu_t = PcMon::GPU_HOT;
    TEST_ASSERT_FALSE(mon_cpu_hot(m));
    TEST_ASSERT_TRUE(mon_gpu_hot(m));
}

void test_mon_ping_now_then_every_4s() {
    MonPing p;
    TEST_ASSERT_TRUE(p.due(500));
    TEST_ASSERT_FALSE(p.due(500 + PcMon::PING_MS - 1));
    TEST_ASSERT_TRUE(p.due(500 + PcMon::PING_MS));
    p.reset();  // abriu de novo: avisa na hora
    TEST_ASSERT_TRUE(p.due(500 + PcMon::PING_MS + 10));
}

void test_apps_message_monitor_bit() {
    DeviceState s;
    s.apply("{\"t\":\"apps\",\"on\":[\"cs2\",\"monitor\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_CS2 | APP_BIT_MONITOR, s.apps_on);
    s.apply("{\"t\":\"apps\",\"on\":[\"monitor\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_MONITOR, s.apps_on);
}

void test_perm_message_show_and_end() {
    DeviceState s;
    TEST_ASSERT_FALSE(s.perm_active(0));
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"perm\",\"id\":7,\"tool\":\"Bash\",\"txt\":\"rm -rf x\",\"s\":25}", 1000));
    TEST_ASSERT_TRUE(s.perm_active(1000));
    TEST_ASSERT_EQUAL_STRING("Bash", s.perm.tool);
    TEST_ASSERT_EQUAL_STRING("rm -rf x", s.perm.txt);
    TEST_ASSERT_TRUE(s.perm_active(1000 + 24999));
    TEST_ASSERT_FALSE(s.perm_active(1000 + 25000));        // o tempo acabou sozinho
    s.apply("{\"t\":\"perm\",\"id\":8,\"tool\":\"Edit\",\"s\":25}", 2000);
    s.apply("{\"t\":\"perm\",\"id\":7,\"end\":1}", 2100);  // fim de um pedido velho: ignora
    TEST_ASSERT_TRUE(s.perm_active(2100));
    s.apply("{\"t\":\"perm\",\"id\":8,\"end\":1}", 2200);
    TEST_ASSERT_FALSE(s.perm_active(2200));
}

void test_ask_message_items() {
    DeviceState s;
    s.apply("{\"t\":\"ask\",\"id\":3,\"i\":1,\"n\":2,\"q\":\"Qual banco?\",\"h\":\"Banco\","
            "\"m\":0,\"o\":[\"Postgres\",\"SQLite\"],\"s\":90}", 0);
    TEST_ASSERT_TRUE(s.ask_active(0));
    TEST_ASSERT_EQUAL(2, s.ask.nopt);
    TEST_ASSERT_EQUAL(3, s.ask.items());          // 2 opções + "no PC"
    s.ask.cursor = 2;
    TEST_ASSERT_TRUE(s.ask.on_pc());
    s.apply("{\"t\":\"ask\",\"id\":4,\"q\":\"Extras?\",\"m\":1,\"o\":[\"a\",\"b\",\"c\",\"d\",\"e\"]}", 0);
    TEST_ASSERT_EQUAL(4, s.ask.nopt);             // no máximo 4
    TEST_ASSERT_EQUAL(6, s.ask.items());          // + Confirmar + no PC
    TEST_ASSERT_EQUAL(0, s.ask.cursor);           // pergunta nova começa do topo
    s.ask.cursor = 4;
    TEST_ASSERT_TRUE(s.ask.on_confirm());
    s.apply("{\"t\":\"ask\",\"id\":4,\"end\":1}", 10);
    TEST_ASSERT_FALSE(s.ask_active(10));
}

void test_weather_message() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"wx\",\"c\":\"Novo Hamburgo\",\"tp\":30,\"fl\":32,\"ic\":\"R\","
                             "\"dy\":1,\"hi\":31,\"lo\":20,\"pp\":80,"
                             "\"h\":[[17,29,\"P\"],[19,26,\"N\"],[21,24,\"C\"],[23,23,\"C\"],[1,22,\"C\"]]}", 0));
    const Weather& w = s.wx;
    TEST_ASSERT_EQUAL_STRING("Novo Hamburgo", w.city);
    TEST_ASSERT_EQUAL(30, w.temp);
    TEST_ASSERT_EQUAL_CHAR('R', w.icon);
    TEST_ASSERT_TRUE(w.has_hilo);
    TEST_ASSERT_EQUAL(80, w.rain);
    TEST_ASSERT_EQUAL(4, w.nhours);                 // no máximo 4
    TEST_ASSERT_EQUAL(19, w.hours[1].hour);
    TEST_ASSERT_EQUAL_CHAR('N', w.hours[1].icon);
    TEST_ASSERT_TRUE(weather_active(w, 1000));
    TEST_ASSERT_FALSE(weather_active(w, Weather::STALE_MS + 1));
    s.apply("{\"t\":\"wx\",\"c\":\"X\",\"tp\":-5,\"ic\":\"?\"}", 10);
    TEST_ASSERT_EQUAL_CHAR('N', s.wx.icon);
    TEST_ASSERT_FALSE(s.wx.has_hilo);
    TEST_ASSERT_EQUAL(-1, s.wx.rain);
    TEST_ASSERT_EQUAL(0, s.wx.nhours);
    s.apply("{\"t\":\"apps\",\"on\":[\"weather\"]}", 10);
    TEST_ASSERT_TRUE(s.apps_on & APP_BIT_WEATHER);
}

void test_alerts_expire_after_30s() {
    DeviceState s;
    s.apply("{\"t\":\"alert\",\"kind\":\"done\",\"proj\":\"a\",\"sid\":\"s1\"}", 1000);
    s.apply("{\"t\":\"alert\",\"kind\":\"waiting\",\"proj\":\"b\",\"sid\":\"s2\"}", 11000);
    TEST_ASSERT_EQUAL(0, s.expire_alerts(1000 + DeviceState::ALERT_MAX_MS - 1));
    TEST_ASSERT_EQUAL(1, s.expire_alerts(1000 + DeviceState::ALERT_MAX_MS));
    TEST_ASSERT_EQUAL(1, s.qlen);
    TEST_ASSERT_EQUAL_STRING("s2", s.current()->sid);
    TEST_ASSERT_EQUAL(1, s.expire_alerts(11000 + DeviceState::ALERT_MAX_MS));
    TEST_ASSERT_NULL(s.current());
}

void test_home_message_and_toggle() {
    DeviceState s;
    s.apply("{\"t\":\"ha\",\"st\":\"ok\",\"it\":[[\"Escritorio\",\"L\",\"on\"],"
            "[\"Trabalhar\",\"C\",\"\"],[\"Sala\",\"T\",\"23.5C\"]]}", 1000);
    Home& h = s.home;
    TEST_ASSERT_EQUAL_CHAR('o', h.st);
    TEST_ASSERT_EQUAL(3, h.n);
    TEST_ASSERT_EQUAL_STRING("23.5C", h.items[2].state);
    TEST_ASSERT_FALSE(h.toggle(2, 2000));               // sensor não aperta
    TEST_ASSERT_TRUE(h.toggle(1, 2000));                // cena roda (estado fica vazio)
    TEST_ASSERT_TRUE(h.toggle(0, 2000));
    TEST_ASSERT_EQUAL_STRING("off", h.items[0].state);
    // o PC manda o estado velho logo depois: continua mostrando o novo
    s.apply("{\"t\":\"ha\",\"st\":\"ok\",\"it\":[[\"Escritorio\",\"L\",\"on\"]]}", 2500);
    TEST_ASSERT_EQUAL_STRING("off", h.items[0].state);
    s.apply("{\"t\":\"ha\",\"st\":\"ok\",\"it\":[[\"Escritorio\",\"L\",\"on\"]]}", 2000 + Home::HOLD_MS);
    TEST_ASSERT_EQUAL_STRING("on", h.items[0].state);   // passou o tempo: vale o PC
    s.apply("{\"t\":\"ha\",\"st\":\"auth\"}", 9000);
    TEST_ASSERT_EQUAL_CHAR('a', h.st);
    TEST_ASSERT_EQUAL(0, h.n);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_home_message_and_toggle);
    RUN_TEST(test_alerts_expire_after_30s);
    RUN_TEST(test_weather_message);
    RUN_TEST(test_ask_message_items);
    RUN_TEST(test_perm_message_show_and_end);
    RUN_TEST(test_format_tokens);
    RUN_TEST(test_format_duration);
    RUN_TEST(test_format_pct);
    RUN_TEST(test_button_bounce_is_ignored);
    RUN_TEST(test_button_short_press);
    RUN_TEST(test_button_long_press_once);
    RUN_TEST(test_usage_null_becomes_minus_one);
    RUN_TEST(test_alert_queue_and_clear);
    RUN_TEST(test_same_sid_replaces);
    RUN_TEST(test_queue_caps_at_four_dropping_oldest);
    RUN_TEST(test_ack_pops_first);
    RUN_TEST(test_garbage_is_rejected);
    RUN_TEST(test_now_state_and_time);
    RUN_TEST(test_long_project_is_truncated_safely);
    RUN_TEST(test_sessions_capped_at_three_and_names_cut);
    RUN_TEST(test_now_with_and_without_new_fields);
    RUN_TEST(test_pace_lines);
    RUN_TEST(test_approach_moves_part_of_the_way_and_snaps);
    RUN_TEST(test_spinner_cycles_every_150ms);
    RUN_TEST(test_slide_offset_eases_from_128_to_0);
    RUN_TEST(test_typed_chars);
    RUN_TEST(test_pc_connected);
    RUN_TEST(test_no_login_and_pace_warn_flags);
    RUN_TEST(test_alert_only_visible_after_boot_and_with_pc);
    RUN_TEST(test_idle_sleeps_after_5_minutes_without_activity);
    RUN_TEST(test_idle_stays_awake_while_claude_works_or_alert);
    RUN_TEST(test_idle_counts_sessions_working_or_waiting);
    RUN_TEST(test_settings_default_volume_on);
    RUN_TEST(test_settings_sanitize_bad_memory);
    RUN_TEST(test_menu_hold_opens_click_moves_and_wraps);
    RUN_TEST(test_menu_edit_volume_and_confirm_saves);
    RUN_TEST(test_menu_back_item_exits);
    RUN_TEST(test_menu_closes_after_a_minute_without_saving);
    RUN_TEST(test_list_first_visible_keeps_cursor_on_screen);
    RUN_TEST(test_settings_new_options_defaults_keep_old_behavior);
    RUN_TEST(test_settings_values_map_to_numbers);
    RUN_TEST(test_menu_extras_page_and_game);
    RUN_TEST(test_done_timeout_counts_from_when_alert_reaches_front);
    RUN_TEST(test_done_timeout_ignores_waiting_alerts);
    RUN_TEST(test_idle_custom_time_and_never);
    RUN_TEST(test_game_starts_with_click_and_jumps);
    RUN_TEST(test_game_no_double_jump_in_air);
    RUN_TEST(test_game_hitting_obstacle_ends_and_restart_waits);
    RUN_TEST(test_game_jump_clears_obstacle);
    RUN_TEST(test_game_spawns_and_speeds_up);
    RUN_TEST(test_game_is_beatable);
    RUN_TEST(test_marquee_offset);
    RUN_TEST(test_limit_color_bands);
    RUN_TEST(test_renew_and_accounts_messages);
    RUN_TEST(test_menu_account_item);
    RUN_TEST(test_launcher_starts_closed_on_first_app);
    RUN_TEST(test_launcher_click_goes_to_next_and_wraps);
    RUN_TEST(test_launcher_hold_opens_and_close_returns_to_same_app);
    RUN_TEST(test_launcher_icon_slides_in_from_right);
    RUN_TEST(test_launcher_close_slides_menu_back_from_left);
    RUN_TEST(test_launcher_single_app_click_does_not_slide);
    RUN_TEST(test_cs2_parse);
    RUN_TEST(test_cs2_bomb_left_not_reset_by_repeat);
    RUN_TEST(test_cs2_bomb_defused_and_exploded_overlays);
    RUN_TEST(test_cs2_bomb_zero_without_news_goes_away);
    RUN_TEST(test_cs2_beep_period_speeds_up);
    RUN_TEST(test_apps_message_sets_bits);
    RUN_TEST(test_visible_apps_skip_disabled);
    RUN_TEST(test_launcher_set_apps_keeps_or_closes);
    RUN_TEST(test_cs2_round_clock);
    RUN_TEST(test_multiclick_counts_after_window);
    RUN_TEST(test_multiclick_double_and_window_restarts);
    RUN_TEST(test_multiclick_triple_fires_right_away);
    RUN_TEST(test_multiclick_reset_drops_pending);
    RUN_TEST(test_music_cmd_mapping);
    RUN_TEST(test_music_message_and_position);
    RUN_TEST(test_music_track_change_time);
    RUN_TEST(test_music_long_text_is_cut);
    RUN_TEST(test_music_time_text);
    RUN_TEST(test_apps_message_music_bit);
    RUN_TEST(test_button_very_long_after_long);
    RUN_TEST(test_app_prefs_defaults);
    RUN_TEST(test_app_prefs_values_and_keys);
    RUN_TEST(test_app_prefs_sanitize);
    RUN_TEST(test_prefs_menu_edit_save_and_back);
    RUN_TEST(test_prefs_menu_times_out_without_saving);
    RUN_TEST(test_idle_ignores_claude_outside_its_app);
    RUN_TEST(test_mon_parse_full);
    RUN_TEST(test_mon_missing_fields_are_unknown);
    RUN_TEST(test_mon_stale_after_silence);
    RUN_TEST(test_mon_history_keeps_last_60_in_order);
    RUN_TEST(test_mon_history_clamps_over_100);
    RUN_TEST(test_mon_hot_thresholds_and_unknown);
    RUN_TEST(test_mon_ping_now_then_every_4s);
    RUN_TEST(test_apps_message_monitor_bit);
    return UNITY_END();
}
