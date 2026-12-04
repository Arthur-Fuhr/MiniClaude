#pragma once
#include "settings.h"

// Grava/lê as configurações na memória que não apaga (NVS do ESP32).
void settings_load(Settings& s);
void settings_save(const Settings& s);
