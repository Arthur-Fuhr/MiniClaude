#pragma once
#include <cstdint>

// App "Música": o que está tocando no PC (mensagem "music", ver pc/miniclaude/plugins/music.py)
// e os comandos do botão (1 clique = tocar/pausar, 2 = próxima, 3 = anterior).

// Conta cliques seguidos: cada clique abre uma janela de WINDOW_MS; quando ela fecha sem
// clique novo, update() entrega quantos foram. No MAX-ésimo entrega na hora (click()).
// Segurar não passa por aqui: quem usa chama reset() e trata o segurar como sempre.
class MultiClick {
public:
    static constexpr uint32_t WINDOW_MS = 350;
    static constexpr uint8_t MAX = 3;

    uint8_t click(uint32_t now_ms);   // MAX se chegou no último, senão 0
    uint8_t update(uint32_t now_ms);  // quantos cliques, quando a janela fecha; senão 0
    void reset() { count_ = 0; }
    bool pending() const { return count_ > 0; }

private:
    uint8_t count_ = 0;
    uint32_t last_ms_ = 0;
};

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
