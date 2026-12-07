// Testes do app Teams.
#include <unity.h>
#include <cstring>

#include "device_state.h"
#include "teams.h"

void setUp() {}
void tearDown() {}

void test_tm_ok_message() {
    DeviceState s;
    TEST_ASSERT_TRUE(s.apply("{\"t\":\"tm\",\"st\":\"ok\",\"pr\":\"B\",\"un\":3,\"mt\":\"Daily\","
                             "\"mi\":12,\"on\":0,\"mu\":0}", 1000));
    const Teams& t = s.tm;
    TEST_ASSERT_EQUAL_CHAR('o', t.st);
    TEST_ASSERT_EQUAL_CHAR('B', t.pr);
    TEST_ASSERT_EQUAL(3, t.unread);
    TEST_ASSERT_TRUE(t.has_meeting);
    TEST_ASSERT_EQUAL_STRING("Daily", t.title);
    TEST_ASSERT_EQUAL(12, t.mins);
    TEST_ASSERT_EQUAL(0, t.mic);
    TEST_ASSERT_TRUE(teams_active(t, 2000));
    TEST_ASSERT_FALSE(teams_active(t, 1000 + Teams::STALE_MS + 1));
    TEST_ASSERT_FALSE(teams_soon(t, 2000));
}

void test_tm_login_and_unknown_status() {
    DeviceState s;
    s.apply("{\"t\":\"tm\",\"st\":\"login\",\"cd\":\"ABCD1234\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('l', s.tm.st);
    TEST_ASSERT_EQUAL_STRING("ABCD1234", s.tm.code);
    TEST_ASSERT_EQUAL(-1, s.tm.mic);
    s.apply("{\"t\":\"tm\",\"st\":\"admin\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('a', s.tm.st);
    TEST_ASSERT_EQUAL_STRING("", s.tm.code);
    s.apply("{\"t\":\"tm\",\"st\":\"???\",\"pr\":\"Z\"}", 0);
    TEST_ASSERT_EQUAL_CHAR('f', s.tm.st);
    TEST_ASSERT_EQUAL_CHAR('O', s.tm.pr);
}

void test_tm_alert_once_per_meeting() {
    Teams t;
    t.apply("ok", "", 'A', 0, "Daily", 9, false, 0, 0);
    TEST_ASSERT_EQUAL(0, t.alert_seq);
    t.apply("ok", "", 'A', 0, "Daily", 5, false, 0, 1000);
    TEST_ASSERT_EQUAL(1, t.alert_seq);
    TEST_ASSERT_TRUE(teams_soon(t, 1000));
    t.apply("ok", "", 'A', 0, "Daily", 4, false, 0, 2000);
    t.apply("ok", "", 'A', 0, "Daily", 0, false, 0, 3000);
    TEST_ASSERT_EQUAL(1, t.alert_seq);
    t.apply("ok", "", 'M', 0, "Daily", 0, true, 0, 4000);  // começou
    TEST_ASSERT_FALSE(teams_soon(t, 4000));
    t.apply("ok", "", 'A', 0, "Daily", 3, false, 0, 5000);  // a de amanhã, mesmo nome
    TEST_ASSERT_EQUAL(2, t.alert_seq);
    t.apply("ok", "", 'A', 0, "Outra", 2, false, 0, 6000);
    TEST_ASSERT_EQUAL(3, t.alert_seq);
}

void test_tm_unread_clamped_and_zero_when_not_ok() {
    Teams t;
    t.apply("ok", "", 'A', 250, nullptr, 0, false, -1, 0);
    TEST_ASSERT_EQUAL(99, t.unread);
    TEST_ASSERT_FALSE(t.has_meeting);
    t.apply("err", "", 'A', 3, "x", 1, false, -1, 0);
    TEST_ASSERT_EQUAL(0, t.unread);
    TEST_ASSERT_FALSE(t.has_meeting);
}

void test_tm_mic_toggle_holds_and_led() {
    Teams t;
    t.apply("ok", "", 'M', 0, "Call", 0, true, 0, 0);
    TEST_ASSERT_FALSE(teams_mic_off(t, 0));
    t.toggle_mic(100);
    TEST_ASSERT_EQUAL(1, t.mic);
    t.apply("ok", "", 'M', 0, "Call", 0, true, 0, 500);  // mensagem velha do PC
    TEST_ASSERT_EQUAL(1, t.mic);
    TEST_ASSERT_TRUE(teams_mic_off(t, 500));
    t.apply("ok", "", 'A', 0, nullptr, 0, false, 1, 100 + Teams::HOLD_MS);
    TEST_ASSERT_EQUAL(1, t.mic);
    TEST_ASSERT_FALSE(teams_mic_off(t, 100 + Teams::HOLD_MS));  // fora de reunião: sem LED
    TEST_ASSERT_EQUAL_STRING("{\"t\":\"tm\",\"a\":\"mute\"}", teams_mute_line());
}

void test_tm_apps_bit_and_colors() {
    DeviceState s;
    s.apply("{\"t\":\"apps\",\"on\":[\"teams\",\"music\"]}", 0);
    TEST_ASSERT_TRUE(s.apps_on & APP_BIT_TEAMS);
    uint8_t r, g, b;
    TEST_ASSERT_TRUE(teams_presence_color('A', r, g, b));
    TEST_ASSERT_TRUE(g > 0 && r == 0);
    TEST_ASSERT_FALSE(teams_presence_color('O', r, g, b));
    TEST_ASSERT_EQUAL_STRING("Em reuniao", teams_presence_name('M'));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_tm_ok_message);
    RUN_TEST(test_tm_login_and_unknown_status);
    RUN_TEST(test_tm_alert_once_per_meeting);
    RUN_TEST(test_tm_unread_clamped_and_zero_when_not_ok);
    RUN_TEST(test_tm_mic_toggle_holds_and_led);
    RUN_TEST(test_tm_apps_bit_and_colors);
    return UNITY_END();
}
