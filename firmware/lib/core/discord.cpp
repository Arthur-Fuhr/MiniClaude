#include "discord.h"

#include <string.h>

static void copy_str(char* dst, unsigned cap, const char* src) {
    strncpy(dst, src ? src : "", cap - 1);
    dst[cap - 1] = '\0';
}

void Discord::apply(const char* st_, const char* ch_, bool mu, bool de, const char* const* us,
                    uint8_t n, uint8_t sp, uint16_t total_, uint32_t now_ms) {
    seen = true;
    last_ms = now_ms;
    st_ = st_ ? st_ : "";
    st = !strcmp(st_, "ok") ? 'o' : !strcmp(st_, "auth") ? 'a' : !strcmp(st_, "err") ? 'e'
       : !strcmp(st_, "cfg") ? 'c' : 'f';
    in_call = st == 'o' && ch_ != nullptr;
    copy_str(ch, sizeof ch, in_call ? ch_ : "");
    nusers = 0;
    if (in_call) {
        for (uint8_t i = 0; i < n && nusers < MAX_USERS; i++) copy_str(users[nusers++], NAME, us[i]);
    }
    nspeak = sp < nusers ? sp : nusers;
    total = total_ > nusers ? total_ : nusers;
    if (local && now_ms - local_ms < HOLD_MS) return;  // acabou de clicar: mantém o que mostra
    local = false;
    mute = mu;
    deaf = de;
}

void Discord::toggle_mute(uint32_t now_ms) {
    if (mute || deaf) mute = deaf = false;
    else mute = true;
    local = true;
    local_ms = now_ms;
}

void Discord::toggle_deaf(uint32_t now_ms) {
    deaf = !deaf;
    local = true;
    local_ms = now_ms;
}

bool discord_active(const Discord& d, uint32_t now_ms) {
    return d.seen && now_ms - d.last_ms <= Discord::STALE_MS;
}

bool discord_mic_off(const Discord& d, uint32_t now_ms) {
    return discord_active(d, now_ms) && d.st == 'o' && d.in_call && (d.mute || d.deaf);
}

DiscordCmd discord_cmd_for(uint8_t clicks) {
    switch (clicks) {
        case 1: return DiscordCmd::Mute;
        case 2: return DiscordCmd::Deaf;
        default: return DiscordCmd::None;
    }
}

const char* discord_cmd_line(DiscordCmd c) {
    switch (c) {
        case DiscordCmd::Mute: return "{\"t\":\"dc\",\"a\":\"mute\"}";
        case DiscordCmd::Deaf: return "{\"t\":\"dc\",\"a\":\"deaf\"}";
        default: return nullptr;
    }
}
