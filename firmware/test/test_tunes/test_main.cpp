// Testes das musiquinhas.
#include <unity.h>

#include "tunes.h"

void setUp() {}
void tearDown() {}

void test_freq_table() {
    TEST_ASSERT_EQUAL_UINT32(0, tune_freq(0));
    TEST_ASSERT_EQUAL_UINT32(880, tune_freq(69));    // lá 440 uma oitava acima
    TEST_ASSERT_EQUAL_UINT32(523, tune_freq(60));  // dó central uma oitava acima
    TEST_ASSERT_EQUAL_UINT32(1047, tune_freq(72));
}

void test_all_tunes_sane() {
    TEST_ASSERT_TRUE(TUNE_COUNT >= 6);
    uint8_t xmas = 0;
    for (uint8_t i = 0; i < TUNE_COUNT; i++) {
        const Tune& t = TUNES[i];
        TEST_ASSERT_TRUE(t.count > 8);
        TEST_ASSERT_TRUE(t.step_ms >= 60 && t.step_ms <= 200);
        uint32_t len = tune_length_ms(t);
        TEST_ASSERT_TRUE(len > 4000 && len < 40000);  // entre 4 s e 40 s
        for (uint8_t k = 0; k < t.count; k++) {
            TEST_ASSERT_TRUE(t.notes[k].len > 0);
            uint32_t f = tune_freq(t.notes[k].pitch);
            TEST_ASSERT_TRUE(t.notes[k].pitch == 0 || (f >= 400 && f <= 3000));
        }
        if (t.tag[0] == 'N') xmas++;
    }
    TEST_ASSERT_TRUE(xmas >= 2);
}

void test_player_plays_gaps_and_stops() {
    TunePlayer p;
    uint32_t f;
    uint16_t beat;
    TEST_ASSERT_FALSE(p.step(0, f, beat));
    p.play(0, 1000);  // Jingle Bells: primeira nota mi, semínima (4 passos)
    const Tune& t = TUNES[0];
    TEST_ASSERT_TRUE(p.step(1000, f, beat));
    TEST_ASSERT_EQUAL_UINT32(tune_freq(64), f);
    TEST_ASSERT_EQUAL(0, beat);
    TEST_ASSERT_TRUE(p.step(1000 + t.step_ms * 4 - 1, f, beat));  // fim da nota: silêncio
    TEST_ASSERT_EQUAL_UINT32(0, f);
    TEST_ASSERT_TRUE(p.step(1000 + t.step_ms * 4, f, beat));      // segunda nota
    TEST_ASSERT_EQUAL_UINT32(tune_freq(64), f);
    TEST_ASSERT_EQUAL(1, beat);
    TEST_ASSERT_TRUE(p.progress(1000 + t.step_ms * 4) > 0);
    uint32_t end = 1000 + tune_length_ms(t);
    TEST_ASSERT_FALSE(p.step(end, f, beat));
    TEST_ASSERT_FALSE(p.playing());
    TEST_ASSERT_EQUAL(0, p.progress(end));
}

void test_player_waits_until_start() {
    TunePlayer p;
    uint32_t f;
    uint16_t beat;
    p.play(0, 1150);  // começa 150 ms depois (bipe do botão)
    TEST_ASSERT_TRUE(p.step(1000, f, beat));
    TEST_ASSERT_EQUAL_UINT32(0, f);
    TEST_ASSERT_TRUE(p.playing());
    TEST_ASSERT_EQUAL(0, p.progress(1000));
    TEST_ASSERT_TRUE(p.step(1150, f, beat));
    TEST_ASSERT_EQUAL_UINT32(tune_freq(64), f);
}

void test_play_out_of_range_stays_stopped() {
    TunePlayer p;
    p.play(TUNE_COUNT, 0);
    TEST_ASSERT_FALSE(p.playing());
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_freq_table);
    RUN_TEST(test_all_tunes_sane);
    RUN_TEST(test_player_plays_gaps_and_stops);
    RUN_TEST(test_player_waits_until_start);
    RUN_TEST(test_play_out_of_range_stays_stopped);
    return UNITY_END();
}
