#pragma once
#include <cstdint>

#include "multi_click.h"

// App "Música": o que está tocando no PC (mensagem "music", ver pc/miniclaude/plugins/music.py)
// e os comandos do botão (1 clique = tocar/pausar, 2 = próxima, 3 = anterior).

enum class MusicCmd : uint8_t { None, Toggle, Next, Prev };
MusicCmd music_cmd_for(uint8_t clicks);
// Linha pro PC ({"t":"media","a":"..."}), sem o '\n'. nullptr pra None.
const char* music_cmd_line(MusicCmd c);

struct Music {
    static constexpr uint32_t STALE_MS = 15000;  // sem mensagem há isso: PC fora

    bool seen = false;
    uint32_t last_ms = 0;
    bool has_track = false;     // false = nada tocando ("abra o Spotify")
    char title[41] = "";
    char artist[31] = "";
    bool playing = false;
    uint32_t pos_ms = 0;        // posição quando chegou a mensagem (pos_at_ms)
    uint32_t pos_at_ms = 0;
    uint32_t dur_ms = 0;        // 0 = o player não diz
    uint32_t track_changed_ms = 0;  // trocou de música (o letreiro recomeça)

    // title nullptr = nada tocando.
    void apply(const char* title, const char* artist, bool playing, int32_t pos_s, int32_t dur_s,
               uint32_t now_ms);
};

bool music_active(const Music& m, uint32_t now_ms);    // o PC mandou algo há pouco
uint32_t music_pos_ms(const Music& m, uint32_t now_ms);  // anda sozinha enquanto toca
void music_time(uint32_t ms, char* out, unsigned n);   // "1:23"
