#pragma once
#include <cstdint>
#include <string>

// 999 | 12,3k | 1,2M  (uma casa, vírgula, arredonda pra baixo)
std::string format_tokens(uint64_t t);
// "--" | "42m" | "1h42"
std::string format_duration(int32_t s);
// "--%" (ausente = -1) | "78%" (limitado a 0..100)
std::string format_pct(int16_t p);
