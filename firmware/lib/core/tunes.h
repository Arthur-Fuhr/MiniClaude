#pragma once
#include <cstdint>

// Musiquinhas do app "Musiquinhas": melodias de domínio público tocadas no buzzer.
// Cada nota é a altura MIDI (60 = dó central; 0 = pausa) e a duração em semicolcheias.
struct Note {
    uint8_t pitch;
    uint8_t len;
};

struct Tune {
    const char* name;   // cabe na tela (até ~18 letras)
    const char* tag;    // "Natal", "Classica"... (linha pequena embaixo do nome)
    const Note* notes;
    uint8_t count;
    uint16_t step_ms;   // duração de uma semicolcheia (o andamento)
};

extern const Tune TUNES[];
extern const uint8_t TUNE_COUNT;

// Frequência em Hz da nota MIDI (uma oitava acima: o buzzer soa melhor no agudo). 0 = pausa.
uint32_t tune_freq(uint8_t pitch);
uint32_t tune_length_ms(const Tune& t);

// Toca uma música por vez, sem travar o loop: o main pergunta a frequência a cada volta.
struct TunePlayer {
    int8_t index = -1;      // música tocando, -1 = parado
    uint32_t start_ms = 0;

    void play(uint8_t i, uint32_t now_ms);
    void stop() { index = -1; }
    bool playing() const { return index >= 0; }
    // Frequência agora (0 = pausa ou entre notas) e em que tempo (semínima) está, pra dança
    // andar no ritmo. Quando a música acaba, para sozinho e devolve false.
    bool step(uint32_t now_ms, uint32_t& freq, uint16_t& beat);
    // 0..1000 do quanto já tocou.
    uint16_t progress(uint32_t now_ms) const;
};
