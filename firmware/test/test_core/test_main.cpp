#include <unity.h>
#include <cstring>

#include "button.h"
#include "device_state.h"
#include "format.h"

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

int main() {
    UNITY_BEGIN();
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
    return UNITY_END();
}
