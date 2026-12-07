// Testes do app Discord (pasta própria pra não brigar com os testes dos outros apps).
#include <unity.h>
#include <cstring>

#include "device_state.h"
#include "discord.h"
#include "multi_click.h"

void setUp() {}
void tearDown() {}

// ---------- cliques seguidos ----------
void test_multiclick_single_after_window() {
    MultiClick m;
    TEST_ASSERT_EQUAL(0, m.click(1000));
    TEST_ASSERT_EQUAL(0, m.update(1000 + MultiClick::WINDOW_MS - 1));
    TEST_ASSERT_TRUE(m.pending());
    TEST_ASSERT_EQUAL(1, m.update(1000 + MultiClick::WINDOW_MS));
    TEST_ASSERT_FALSE(m.pending());
    TEST_ASSERT_EQUAL(0, m.update(5000));
}

void test_multiclick_double() {
    MultiClick m;
    m.click(1000);
    TEST_ASSERT_EQUAL(0, m.update(1200));
    m.click(1200);
    TEST_ASSERT_EQUAL(0, m.update(1450));  // a janela recomeça no segundo clique
    TEST_ASSERT_EQUAL(2, m.update(1200 + MultiClick::WINDOW_MS));
}

void test_multiclick_max_is_immediate_and_reset_cancels() {
    MultiClick m;
    m.click(0);
    m.click(100);
    TEST_ASSERT_EQUAL(MultiClick::MAX, m.click(200));
    TEST_ASSERT_FALSE(m.pending());
    m.click(1000);
    m.reset();
    TEST_ASSERT_EQUAL(0, m.update(9000));
}

// ---------- comandos ----------
void test_discord_cmd_for_clicks() {
    TEST_ASSERT_EQUAL(DiscordCmd::Mute, discord_cmd_for(1));
    TEST_ASSERT_EQUAL(DiscordCmd::Deaf, discord_cmd_for(2));
    TEST_ASSERT_EQUAL(DiscordCmd::None, discord_cmd_for(3));
    TEST_ASSERT_EQUAL(DiscordCmd::None, discord_cmd_for(0));
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"dc\",\"a\":\"mute\"}", discord_cmd_line(DiscordCmd::Mute));
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"dc\",\"a\":\"deaf\"}", discord_cmd_line(DiscordCmd::Deaf));
    TEST_ASSERT_NULL(discord_cmd_line(DiscordCmd::None));
}

// ---------- mensagem "dc" ----------
void test_dc_message_in_call() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply(
        "{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"Geral\",\"mu\":true,\"de\":false,"
        "\"us\":[\"Caio\",\"Ana\",\"beto\"],\"sp\":1}", 1000));
    const Discord& d = s.dc;
    TEST_ASSERT_TRUE(discord_active(d, 1000));
    TEST_ASSERT_EQUAL_CHAR('o', d.st);
    TEST_ASSERT_TRUE(d.in_call);
    TEST_ASSERT_EQUAL_STRING("Geral", d.ch);
    TEST_ASSERT_TRUE(d.mute);
    TEST_ASSERT_FALSE(d.deaf);
    TEST_ASSERT_EQUAL(3, d.nusers);
    TEST_ASSERT_EQUAL_STRING("Caio", d.users[0]);
    TEST_ASSERT_EQUAL_STRING("beto", d.users[2]);
    TEST_ASSERT_EQUAL(1, d.nspeak);
    TEST_ASSERT_EQUAL(3, d.total);
}

void test_dc_message_out_of_call_and_statuses() {
    DeviceState s;
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"mu\":false,\"de\":false}", 0);
    TEST_ASSERT_FALSE(s.dc.in_call);
    TEST_ASSERT_EQUAL(0, s.dc.nusers);
    s.apply("{\"t\":\"dc\",\"st\":\"off\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('f', s.dc.st);
    s.apply("{\"t\":\"dc\",\"st\":\"auth\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('a', s.dc.st);
    s.apply("{\"t\":\"dc\",\"st\":\"err\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('e', s.dc.st);
    s.apply("{\"t\":\"dc\",\"st\":\"cfg\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('c', s.dc.st);
}

void test_dc_message_caps_users_and_names() {
    DeviceState s;
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"Um canal com nome bem comprido mesmo\","
            "\"mu\":false,\"de\":false,"
            "\"us\":[\"a\",\"b\",\"c\",\"d\",\"e\",\"f\",\"g\",\"h\"],\"sp\":9,\"n\":12}", 0);
    TEST_ASSERT_EQUAL(Discord::MAX_USERS, s.dc.nusers);
    TEST_ASSERT_EQUAL(Discord::MAX_USERS, s.dc.nspeak);
    TEST_ASSERT_EQUAL(12, s.dc.total);
    TEST_ASSERT_EQUAL(Discord::CH - 1, (int)strlen(s.dc.ch));
}

void test_dc_goes_stale() {
    DeviceState s;
    TEST_ASSERT_FALSE(discord_active(s.dc, 0));
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":true,\"de\":false}", 1000);
    TEST_ASSERT_TRUE(discord_active(s.dc, 1000 + Discord::STALE_MS));
    TEST_ASSERT_FALSE(discord_active(s.dc, 1001 + Discord::STALE_MS));
}

void test_apps_message_sets_discord_bit() {
    DeviceState s;
    s.apply("{\"t\":\"apps\",\"on\":[\"discord\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_DISCORD, s.apps_on & APP_BIT_DISCORD);
    s.apply("{\"t\":\"apps\",\"on\":[\"cs2\",\"discord\"]}", 0);
    TEST_ASSERT_EQUAL(APP_BIT_CS2 | APP_BIT_DISCORD, s.apps_on);
    s.apply("{\"t\":\"apps\",\"on\":[]}", 0);
    TEST_ASSERT_EQUAL(0, s.apps_on);
}

// ---------- mudo na hora (antes do PC confirmar) ----------
void test_local_toggle_shows_right_away_and_survives_old_message() {
    DeviceState s;
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":false,\"de\":false}", 1000);
    s.dc.toggle_mute(1100);
    TEST_ASSERT_TRUE(s.dc.mute);
    // mensagem que o PC mandou antes de receber o comando: não desfaz o que a pessoa vê
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":false,\"de\":false}", 1200);
    TEST_ASSERT_TRUE(s.dc.mute);
    // passou o tempo: vale o que o PC diz
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":false,\"de\":false}",
            1100 + Discord::HOLD_MS);
    TEST_ASSERT_FALSE(s.dc.mute);
}

void test_local_toggle_like_discord() {
    Discord d;
    d.toggle_deaf(0);
    TEST_ASSERT_TRUE(d.deaf);
    d.toggle_mute(10);  // surdo + clique no mudo: sai dos dois
    TEST_ASSERT_FALSE(d.deaf);
    TEST_ASSERT_FALSE(d.mute);
    d.toggle_mute(20);
    TEST_ASSERT_TRUE(d.mute);
    d.toggle_mute(30);
    TEST_ASSERT_FALSE(d.mute);
}

// ---------- LED vermelho ----------
void test_mic_off_only_in_call() {
    DeviceState s;
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"mu\":true,\"de\":false}", 0);
    TEST_ASSERT_FALSE(discord_mic_off(s.dc, 0));  // fora de call: sem luz
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":true,\"de\":false}", 0);
    TEST_ASSERT_TRUE(discord_mic_off(s.dc, 0));
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":false,\"de\":true}", 0);
    TEST_ASSERT_TRUE(discord_mic_off(s.dc, 0));  // surdo também cala o microfone
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":false,\"de\":false}", 0);
    TEST_ASSERT_FALSE(discord_mic_off(s.dc, 0));
    s.apply("{\"t\":\"dc\",\"st\":\"ok\",\"ch\":\"G\",\"mu\":true,\"de\":false}", 0);
    TEST_ASSERT_FALSE(discord_mic_off(s.dc, 1 + Discord::STALE_MS));  // PC sumiu: apaga
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_multiclick_single_after_window);
    RUN_TEST(test_multiclick_double);
    RUN_TEST(test_multiclick_max_is_immediate_and_reset_cancels);
    RUN_TEST(test_discord_cmd_for_clicks);
    RUN_TEST(test_dc_message_in_call);
    RUN_TEST(test_dc_message_out_of_call_and_statuses);
    RUN_TEST(test_dc_message_caps_users_and_names);
    RUN_TEST(test_dc_goes_stale);
    RUN_TEST(test_apps_message_sets_discord_bit);
    RUN_TEST(test_local_toggle_shows_right_away_and_survives_old_message);
    RUN_TEST(test_local_toggle_like_discord);
    RUN_TEST(test_mic_off_only_in_call);
    return UNITY_END();
}
