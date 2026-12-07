#include "weather.h"

#include <string.h>

static int8_t clamp_t(int v) { return (int8_t)(v < -99 ? -99 : v > 99 ? 99 : v); }

void Weather::apply(const char* city_, int temp_, int feels_, char icon_, bool day_, bool hilo,
                    int hi_, int lo_, int rain_, uint32_t now_ms) {
    seen = true;
    last_ms = now_ms;
    strncpy(city, city_ ? city_ : "", sizeof city - 1);
    city[sizeof city - 1] = '\0';
    temp = clamp_t(temp_);
    feels = clamp_t(feels_);
    icon = icon_ && strchr("CPNFRST", icon_) ? icon_ : 'N';
    day = day_;
    has_hilo = hilo;
    hi = clamp_t(hi_);
    lo = clamp_t(lo_);
    rain = (int8_t)(rain_ < 0 ? -1 : rain_ > 100 ? 100 : rain_);
    nhours = 0;
}

void Weather::add_hour(int hour, int temp_, char icon_) {
    if (nhours >= HOURS) return;
    Hour& h = hours[nhours++];
    h.hour = (uint8_t)(hour < 0 ? 0 : hour > 23 ? 23 : hour);
    h.temp = clamp_t(temp_);
    h.icon = icon_ && strchr("CPNFRST", icon_) ? icon_ : 'N';
}

bool weather_active(const Weather& w, uint32_t now_ms) {
    return w.seen && now_ms - w.last_ms <= Weather::STALE_MS;
}

const char* weather_name(char icon) {
    switch (icon) {
        case 'C': return "Limpo";
        case 'P': return "Poucas nuvens";
        case 'N': return "Nublado";
        case 'F': return "Neblina";
        case 'R': return "Chuva";
        case 'S': return "Neve";
        case 'T': return "Trovoada";
        default: return "";
    }
}
