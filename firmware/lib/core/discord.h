#pragma once
#include <cstdint>

// App "Discord": a call de voz vinda do PC (mensagem "dc", ver pc/miniclaude/plugins/discord.py)
// e os comandos do botão (1 clique = mudo, 2 cliques = surdo).
struct Discord {
    static constexpr uint32_t STALE_MS = 15000;  // sem mensagem há isso: PC fora
    static constexpr uint32_t HOLD_MS = 2000;    // depois de um clique, o que o aparelho mostra
                                                 // vale mais que mensagem velha do PC
    static constexpr uint8_t MAX_USERS = 6;
    static constexpr uint8_t NAME = 11;
    static constexpr uint8_t CH = 21;

    bool seen = false;
    uint32_t last_ms = 0;
    char st = 'f';      // 'o' ok, 'f' Discord fechado, 'a' autorizando, 'e' recusou, 'c' configurar
    bool in_call = false;
    char ch[CH] = "";
    bool mute = false, deaf = false;
    char users[MAX_USERS][NAME] = {};  // os primeiros nspeak estão falando
    uint8_t nusers = 0, nspeak = 0;
    uint16_t total = 0;                // quantos estão na call (pode passar de MAX_USERS)
    uint32_t local_ms = 0;
    bool local = false;                // clicou há pouco (HOLD_MS)

    // st: "ok"/"off"/"auth"/"err"/"cfg". ch nullptr = fora de call. total 0 = n.
    void apply(const char* st, const char* ch, bool mu, bool de, const char* const* users,
               uint8_t n, uint8_t sp, uint16_t total, uint32_t now_ms);
    // Mostra na hora o que o clique vai fazer (o PC confirma depois). Igual ao Discord:
    // clicar no mudo estando surdo sai dos dois.
    void toggle_mute(uint32_t now_ms);
    void toggle_deaf(uint32_t now_ms);
};

bool discord_active(const Discord& d, uint32_t now_ms);   // o PC mandou algo há pouco
bool discord_mic_off(const Discord& d, uint32_t now_ms);  // numa call com mudo ou surdo (LED)

enum class DiscordCmd : uint8_t { None, Mute, Deaf };
DiscordCmd discord_cmd_for(uint8_t clicks);
// Linha pro PC ({"t":"dc","a":"..."}), sem o '\n'. nullptr pra None.
const char* discord_cmd_line(DiscordCmd c);

// Bit do app no "apps" (DeviceState::apps_on). CS2 = 1, Música = 2.
static constexpr uint8_t APP_BIT_DISCORD = 4;
