#pragma once

// Pinos (ver docs/wiring.md)
#define PIN_SDA 21
#define PIN_SCL 22
#define PIN_BUTTON 4      // outro lado do botão no GND
#define PIN_BUZZER 25     // buzzer passivo
#define PIN_LED_R 26
#define PIN_LED_G 27
#define PIN_LED_B 14

// 0 = LED RGB de catodo comum (comum no GND); 1 = anodo comum (comum no 3V3)
#define LED_COMMON_ANODE 0

#define SERIAL_BAUD 115200
#define PC_TIMEOUT_MS 15000UL
#define MUTE_MS 3600000UL
#ifndef FW_VERSION  // vem do arquivo VERSION da raiz (firmware/version.py)
#define FW_VERSION "dev"
#endif
