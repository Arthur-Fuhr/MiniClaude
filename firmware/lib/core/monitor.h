#pragma once
#include <cstdint>

// Monitor do PC (mensagem "mon", ver pc/miniclaude/plugins/monitor.py): uso de CPU, GPU e
// RAM e temperaturas. O PC só manda com o app aberto (o app avisa com {"t":"mon","on":1}).
// Valor que o PC não conseguiu ler (ex.: temperatura da CPU sem o LibreHardwareMonitor) = -1.

static constexpr uint8_t APP_BIT_MONITOR = 8;  // bit em DeviceState::apps_on ("monitor")

struct PcMon {
    static constexpr uint32_t STALE_MS = 5000;   // sem amostra há isso: "abra o MiniClaude no PC"
    static constexpr uint8_t HIST = 60;          // gráfico: uma amostra por segundo, ~60 s
    static constexpr uint8_t NONE = 255;         // no histórico: não sabia o valor
    static constexpr int16_t CPU_HOT = 90;       // °C: aviso discreto (sem bip)
    static constexpr int16_t GPU_HOT = 83;
    static constexpr uint32_t PING_MS = 4000;    // app aberto: avisa o PC a cada 4 s

    bool seen = false;
    uint32_t last_ms = 0;
    int16_t cpu = -1, ram = -1, gpu = -1;        // %
    int16_t cpu_t = -1, gpu_t = -1;              // °C
    int16_t ram_used10 = -1, ram_total = -1;     // GB (usada em décimos)
    int32_t vram_used = -1, vram_total = -1;     // MB
    int16_t gpu_w = -1, gpu_mhz = -1, gpu_fan = -1;
    char gpu_name[15] = "";

    uint8_t hist_cpu[HIST] = {};
    uint8_t hist_gpu[HIST] = {};
    uint8_t hist_n = 0;     // quantas amostras guardadas (até HIST)
    uint8_t hist_head = 0;  // onde entra a próxima

    // Amostra nova (já lida do JSON). Entra no histórico.
    void apply(int16_t cpu, int16_t ram, int16_t gpu, int16_t cpu_t, int16_t gpu_t,
               int16_t ram_used10, int16_t ram_total, int32_t vram_used, int32_t vram_total,
               int16_t gpu_w, int16_t gpu_mhz, int16_t gpu_fan, const char* gpu_name,
               uint32_t now_ms);
    // i = 0 é a mais antiga guardada; NONE = não sabia.
    uint8_t hist(bool gpu, uint8_t i) const;
};

bool mon_active(const PcMon& m, uint32_t now_ms);  // recebeu amostra há pouco
bool mon_cpu_hot(const PcMon& m);
bool mon_gpu_hot(const PcMon& m);

// Avisa o PC que o app está aberto: na hora de abrir e depois a cada PING_MS.
struct MonPing {
    bool sent = false;
    uint32_t last_ms = 0;
    void reset() { sent = false; }
    bool due(uint32_t now_ms);
};
