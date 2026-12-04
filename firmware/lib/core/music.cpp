#include "music.h"

#include <stdio.h>
#include <string.h>

uint8_t MultiClick::click(uint32_t now_ms) {
    count_++;
    last_ms_ = now_ms;
    if (count_ >= MAX) {
        count_ = 0;
        return MAX;
    }
    return 0;
}

uint8_t MultiClick::update(uint32_t now_ms) {
    if (count_ == 0 || now_ms - last_ms_ < WINDOW_MS) return 0;
    uint8_t n = count_;
    count_ = 0;
    return n;
}

MusicCmd music_cmd_for(uint8_t clicks) {
    switch (clicks) {
        case 1: return MusicCmd::Toggle;
        case 2: return MusicCmd::Next;
        case 3: return MusicCmd::Prev;
        default: return MusicCmd::None;
    }
}

const char* music_cmd_line(MusicCmd c) {
    switch (c) {
        case MusicCmd::Toggle: return "{\"t\":\"media\",\"a\":\"toggle\"}";
        case MusicCmd::Next: return "{\"t\":\"media\",\"a\":\"next\"}";
        case MusicCmd::Prev: return "{\"t\":\"media\",\"a\":\"prev\"}";
        default: return nullptr;
    }
}

static void copy_str(char* dst, size_t cap, const char* src) {
    strncpy(dst, src ? src : "", cap - 1);
    dst[cap - 1] = '\0';
}

void Music::apply(const char* title_, const char* artist_, bool playing_, int32_t pos_s,
                  int32_t dur_s, uint32_t now_ms) {
    seen = true;
    last_ms = now_ms;
    if (!title_) {
        if (has_track) track_changed_ms = now_ms;
        has_track = false;
        playing = false;
        return;
    }
    char t[sizeof title];
    copy_str(t, sizeof t, title_);
    if (!has_track || strcmp(t, title) != 0) track_changed_ms = now_ms;
    has_track = true;
    memcpy(title, t, sizeof title);
    copy_str(artist, sizeof artist, artist_);
    playing = playing_;
    pos_ms = pos_s > 0 ? (uint32_t)pos_s * 1000 : 0;
    dur_ms = dur_s > 0 ? (uint32_t)dur_s * 1000 : 0;
    pos_at_ms = now_ms;
}

bool music_active(const Music& m, uint32_t now_ms) {
    return m.seen && now_ms - m.last_ms <= Music::STALE_MS;
}

uint32_t music_pos_ms(const Music& m, uint32_t now_ms) {
    if (m.dur_ms == 0) return 0;
    uint32_t p = m.pos_ms + (m.playing ? now_ms - m.pos_at_ms : 0);
    return p > m.dur_ms ? m.dur_ms : p;
}

void music_time(uint32_t ms, char* out, unsigned n) {
    uint32_t s = ms / 1000;
    snprintf(out, n, "%lu:%02lu", (unsigned long)(s / 60), (unsigned long)(s % 60));
}
