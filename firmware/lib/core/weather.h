#pragma once
#include <cstdint>

// App "Clima": tempo vindo do PC (mensagem "wx", ver pc/miniclaude/plugins/weather.py).
struct Weather {
    static constexpr uint32_t STALE_MS = 30UL * 60 * 1000;  // sem novidade há 30 min: velho
    static constexpr uint8_t HOURS = 4;

    struct Hour {
        uint8_t hour;
        int8_t temp;
        char icon;
    };

    bool seen = false;
    uint32_t last_ms = 0;
    char city[19] = "";
    int8_t temp = 0, feels = 0;
    char icon = 'N';   // C limpo, P poucas nuvens, N nublado, F neblina, R chuva, S neve, T trovoada
    bool day = true;
    bool has_hilo = false;
    int8_t hi = 0, lo = 0;
    int8_t rain = -1;  // chance de chuva no dia (%), -1 = não sabe
    Hour hours[HOURS] = {};
    uint8_t nhours = 0;

    void apply(const char* city, int temp, int feels, char icon, bool day, bool has_hilo, int hi,
               int lo, int rain, uint32_t now_ms);
    void add_hour(int hour, int temp, char icon);  // depois do apply, na ordem
};

bool weather_active(const Weather& w, uint32_t now_ms);
const char* weather_name(char icon);  // "Chuva", "Limpo"...

static constexpr uint8_t APP_BIT_WEATHER = 32;  // bit em DeviceState::apps_on ("weather")
