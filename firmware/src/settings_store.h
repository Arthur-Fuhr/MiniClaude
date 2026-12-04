#pragma once
#include "prefs.h"
#include "settings.h"

// Grava/lê as configurações na memória que não apaga (NVS do ESP32).
void settings_load(Settings& s);
void settings_save(const Settings& s);
// Ajustes de cada app (prefs.h): ler todos ao ligar, gravar o de um app.
void prefs_load_all();
void prefs_save(const AppPrefs& p);
// Recorde do joguinho do pulo.
uint32_t settings_load_best();
void settings_save_best(uint32_t best);
