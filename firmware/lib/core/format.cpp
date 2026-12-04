#include "format.h"

#include <cstdio>

std::string format_tokens(uint64_t t) {
    char buf[24];
    if (t < 1000) {
        snprintf(buf, sizeof buf, "%u", (unsigned)t);
    } else if (t < 1000000) {
        uint64_t tenths = t / 100;  // 12345 -> 123 -> "12,3k"
        snprintf(buf, sizeof buf, "%u,%uk", (unsigned)(tenths / 10), (unsigned)(tenths % 10));
    } else {
        uint64_t tenths = t / 100000;
        snprintf(buf, sizeof buf, "%u,%uM", (unsigned)(tenths / 10), (unsigned)(tenths % 10));
    }
    return buf;
}

std::string format_duration(int32_t s) {
    if (s < 0) return "--";
    char buf[16];
    int32_t m = s / 60;
    if (s < 3600) {
        snprintf(buf, sizeof buf, "%dm", (int)m);
    } else {
        snprintf(buf, sizeof buf, "%dh%02d", (int)(m / 60), (int)(m % 60));
    }
    return buf;
}

std::string format_pct(int16_t p) {
    if (p < 0) return "--%";
    if (p > 100) p = 100;
    char buf[8];
    snprintf(buf, sizeof buf, "%d%%", (int)p);
    return buf;
}
