#include "monitor.h"

#include <cstring>

static uint8_t hist_val(int16_t pct) {
    if (pct < 0) return PcMon::NONE;
    return (uint8_t)(pct > 100 ? 100 : pct);
}

void PcMon::apply(int16_t cpu_, int16_t ram_, int16_t gpu_, int16_t cpu_t_, int16_t gpu_t_,
                  int16_t ram_used10_, int16_t ram_total_, int32_t vram_used_,
                  int32_t vram_total_, int16_t gpu_w_, int16_t gpu_mhz_, int16_t gpu_fan_,
                  const char* gpu_name_, uint32_t now_ms) {
    cpu = cpu_; ram = ram_; gpu = gpu_; cpu_t = cpu_t_; gpu_t = gpu_t_;
    ram_used10 = ram_used10_; ram_total = ram_total_;
    vram_used = vram_used_; vram_total = vram_total_;
    gpu_w = gpu_w_; gpu_mhz = gpu_mhz_; gpu_fan = gpu_fan_;
    strncpy(gpu_name, gpu_name_ ? gpu_name_ : "", sizeof gpu_name - 1);
    gpu_name[sizeof gpu_name - 1] = '\0';

    hist_cpu[hist_head] = hist_val(cpu);
    hist_gpu[hist_head] = hist_val(gpu);
    hist_head = (uint8_t)((hist_head + 1) % HIST);
    if (hist_n < HIST) hist_n++;
    seen = true;
    last_ms = now_ms;
}

uint8_t PcMon::hist(bool gpu_, uint8_t i) const {
    if (i >= hist_n) return NONE;
    uint8_t idx = (uint8_t)((hist_head + HIST - hist_n + i) % HIST);
    return gpu_ ? hist_gpu[idx] : hist_cpu[idx];
}

bool mon_active(const PcMon& m, uint32_t now_ms) {
    return m.seen && now_ms - m.last_ms <= PcMon::STALE_MS;
}

bool mon_cpu_hot(const PcMon& m) { return m.cpu_t >= PcMon::CPU_HOT; }
bool mon_gpu_hot(const PcMon& m) { return m.gpu_t >= PcMon::GPU_HOT; }

bool MonPing::due(uint32_t now_ms) {
    if (sent && now_ms - last_ms < PcMon::PING_MS) return false;
    sent = true;
    last_ms = now_ms;
    return true;
}
