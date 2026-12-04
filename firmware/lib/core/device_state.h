#pragma once
#include <cstdint>

struct Alert {
    char kind;      // 'd' = pronto, 'w' = esperando você
    char proj[25];
    char sid[9];
};

// Estado mais recente recebido do PC (protocolo em docs/superpowers/specs).
struct DeviceState {
    static constexpr uint8_t MAX_ALERTS = 4;

    int16_t h5 = -1, wk = -1;   // -1 = desconhecido
    uint64_t tok = 0;
    int32_t rst = -1;
    char now_state = 'i';       // 'w' trabalhando, 'i' parado, 'a' esperando
    int64_t epoch_at_ms = 0;    // epoch (s) recebido no momento epoch_set_ms
    uint32_t epoch_set_ms = 0;
    int32_t tz = 0;
    uint32_t last_msg_ms = 0;
    Alert queue[MAX_ALERTS] = {};
    uint8_t qlen = 0;

    bool apply(const char* json_line, uint32_t now_ms);
    void ack();
    const Alert* current() const;

private:
    void remove_at(uint8_t i);
};
