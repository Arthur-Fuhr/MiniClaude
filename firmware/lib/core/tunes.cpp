#include "tunes.h"

// ---------- melodias (domínio público) ----------
// Escritas em dó, com semicolcheia = 1. Semínima = 4, mínima = 8.

static const Note JINGLE[] = {  // Jingle Bells (James Lord Pierpont, 1857)
    {64, 4}, {64, 4}, {64, 8}, {64, 4}, {64, 4}, {64, 8}, {64, 4}, {67, 4}, {60, 6}, {62, 2},
    {64, 16}, {65, 4}, {65, 4}, {65, 6}, {65, 2}, {65, 4}, {64, 4}, {64, 4}, {64, 2}, {64, 2},
    {64, 4}, {62, 4}, {62, 4}, {64, 4}, {62, 8}, {67, 8},
    {64, 4}, {64, 4}, {64, 8}, {64, 4}, {64, 4}, {64, 8}, {64, 4}, {67, 4}, {60, 6}, {62, 2},
    {64, 16}, {65, 4}, {65, 4}, {65, 6}, {65, 2}, {65, 4}, {64, 4}, {64, 4}, {64, 2}, {64, 2},
    {67, 4}, {67, 4}, {65, 4}, {62, 4}, {60, 16},
};

static const Note SILENT[] = {  // Noite Feliz (Franz Gruber, 1818)
    {67, 3}, {69, 1}, {67, 2}, {64, 6}, {67, 3}, {69, 1}, {67, 2}, {64, 6},
    {74, 4}, {74, 2}, {71, 6}, {72, 4}, {72, 2}, {67, 6},
    {69, 4}, {69, 2}, {72, 3}, {71, 1}, {69, 2}, {67, 3}, {69, 1}, {67, 2}, {64, 6},
    {69, 4}, {69, 2}, {72, 3}, {71, 1}, {69, 2}, {67, 3}, {69, 1}, {67, 2}, {64, 6},
    {74, 4}, {74, 2}, {77, 3}, {74, 1}, {71, 2}, {72, 6}, {76, 6},
    {72, 3}, {67, 1}, {64, 2}, {67, 3}, {65, 1}, {62, 2}, {60, 12},
};

static const Note DECK[] = {  // Deck the Halls (melodia galesa tradicional)
    {67, 6}, {65, 2}, {64, 4}, {62, 4}, {60, 4}, {62, 4}, {64, 4}, {60, 4},
    {62, 2}, {64, 2}, {65, 2}, {62, 2}, {64, 6}, {62, 2}, {60, 4}, {59, 4}, {60, 8},
    {67, 6}, {65, 2}, {64, 4}, {62, 4}, {60, 4}, {62, 4}, {64, 4}, {60, 4},
    {62, 2}, {64, 2}, {65, 2}, {62, 2}, {64, 6}, {62, 2}, {60, 4}, {59, 4}, {60, 8},
};

static const Note BIRTHDAY[] = {  // Parabéns pra você (Hill, 1893)
    {67, 3}, {67, 1}, {69, 4}, {67, 4}, {72, 4}, {71, 8},
    {67, 3}, {67, 1}, {69, 4}, {67, 4}, {74, 4}, {72, 8},
    {67, 3}, {67, 1}, {79, 4}, {76, 4}, {72, 4}, {71, 4}, {69, 8},
    {77, 3}, {77, 1}, {76, 4}, {72, 4}, {74, 4}, {72, 8},
};

static const Note TWINKLE[] = {  // Brilha, brilha, estrelinha (canção francesa, séc. XVIII)
    {60, 4}, {60, 4}, {67, 4}, {67, 4}, {69, 4}, {69, 4}, {67, 8},
    {65, 4}, {65, 4}, {64, 4}, {64, 4}, {62, 4}, {62, 4}, {60, 8},
    {67, 4}, {67, 4}, {65, 4}, {65, 4}, {64, 4}, {64, 4}, {62, 8},
    {67, 4}, {67, 4}, {65, 4}, {65, 4}, {64, 4}, {64, 4}, {62, 8},
    {60, 4}, {60, 4}, {67, 4}, {67, 4}, {69, 4}, {69, 4}, {67, 8},
    {65, 4}, {65, 4}, {64, 4}, {64, 4}, {62, 4}, {62, 4}, {60, 8},
};

static const Note ODE[] = {  // Ode à Alegria (Beethoven, 1824)
    {64, 4}, {64, 4}, {65, 4}, {67, 4}, {67, 4}, {65, 4}, {64, 4}, {62, 4},
    {60, 4}, {60, 4}, {62, 4}, {64, 4}, {64, 6}, {62, 2}, {62, 8},
    {64, 4}, {64, 4}, {65, 4}, {67, 4}, {67, 4}, {65, 4}, {64, 4}, {62, 4},
    {60, 4}, {60, 4}, {62, 4}, {64, 4}, {62, 6}, {60, 2}, {60, 8},
};

static const Note ELISE[] = {  // Para Elisa (Beethoven, 1810)
    {76, 2}, {75, 2}, {76, 2}, {75, 2}, {76, 2}, {71, 2}, {74, 2}, {72, 2}, {69, 4}, {0, 2},
    {60, 2}, {64, 2}, {69, 2}, {71, 4}, {0, 2}, {64, 2}, {68, 2}, {71, 2}, {72, 4}, {0, 2},
    {64, 2}, {76, 2}, {75, 2}, {76, 2}, {75, 2}, {76, 2}, {71, 2}, {74, 2}, {72, 2}, {69, 4},
    {0, 2}, {60, 2}, {64, 2}, {69, 2}, {71, 4}, {0, 2}, {64, 2}, {72, 2}, {71, 2}, {69, 8},
};

static const Note THEME[] = {  // Tema do MiniClaude (original)
    {60, 2}, {64, 2}, {67, 2}, {72, 4}, {67, 2}, {72, 6}, {0, 2},
    {70, 2}, {69, 2}, {67, 2}, {65, 2}, {67, 4}, {64, 4}, {0, 2},
    {65, 2}, {67, 2}, {69, 2}, {72, 2}, {74, 4}, {76, 2}, {74, 2}, {72, 8},
};

#define TUNE(name, tag, notes, step) {name, tag, notes, sizeof(notes) / sizeof(notes[0]), step}

const Tune TUNES[] = {
    TUNE("Jingle Bells", "Natal", JINGLE, 105),
    TUNE("Noite Feliz", "Natal", SILENT, 150),
    TUNE("Deck the Halls", "Natal", DECK, 110),
    TUNE("Parabens pra voce", "Aniversario", BIRTHDAY, 115),
    TUNE("Brilha Estrelinha", "Infantil", TWINKLE, 120),
    TUNE("Ode a Alegria", "Classica", ODE, 115),
    TUNE("Para Elisa", "Classica", ELISE, 95),
    TUNE("Tema MiniClaude", "Original", THEME, 90),
};
const uint8_t TUNE_COUNT = sizeof(TUNES) / sizeof(TUNES[0]);

// ---------- tocador ----------

uint32_t tune_freq(uint8_t pitch) {
    if (!pitch) return 0;
    // dó..si da oitava 5 (Hz x 10), e sobe/desce de oitava dobrando
    static const uint32_t C5[12] = {5233, 5544, 5873, 6223, 6593, 6985,
                                    7400, 7840, 8306, 8800, 9323, 9878};
    int p = pitch + 12;  // uma oitava acima
    int octave = p / 12 - 6, k = p % 12;
    uint32_t f = C5[k];
    while (octave > 0) { f *= 2; octave--; }
    while (octave < 0) { f /= 2; octave++; }
    return (f + 5) / 10;
}

uint32_t tune_length_ms(const Tune& t) {
    uint32_t steps = 0;
    for (uint8_t i = 0; i < t.count; i++) steps += t.notes[i].len;
    return steps * t.step_ms;
}

void TunePlayer::play(uint8_t i, uint32_t now_ms) {
    index = i < TUNE_COUNT ? (int8_t)i : -1;
    start_ms = now_ms;
}

bool TunePlayer::step(uint32_t now_ms, uint32_t& freq, uint16_t& beat) {
    freq = 0;
    beat = 0;
    if (index < 0) return false;
    const Tune& t = TUNES[index];
    if ((int32_t)(now_ms - start_ms) < 0) return true;  // ainda não começou (espera o bipe)
    uint32_t el = now_ms - start_ms;
    beat = (uint16_t)(el / (t.step_ms * 4u));
    uint32_t at = 0;
    for (uint8_t i = 0; i < t.count; i++) {
        uint32_t dur = (uint32_t)t.notes[i].len * t.step_ms;
        if (el < at + dur) {
            // nota soa 85% do tempo: o silêncio curto separa notas iguais seguidas
            if (el - at < dur * 85 / 100) freq = tune_freq(t.notes[i].pitch);
            return true;
        }
        at += dur;
    }
    index = -1;  // acabou
    return false;
}

uint16_t TunePlayer::progress(uint32_t now_ms) const {
    if (index < 0) return 0;
    uint32_t len = tune_length_ms(TUNES[index]);
    if ((int32_t)(now_ms - start_ms) < 0) return 0;
    uint32_t el = now_ms - start_ms;
    return (uint16_t)(len ? (el >= len ? 1000 : el * 1000 / len) : 0);
}
