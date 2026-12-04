#include "feedback.h"

#include <Arduino.h>
#include <math.h>

#include "config.h"

// Compatível com o core Arduino-ESP32 2.x (canais) e 3.x (por pino).
#if ESP_ARDUINO_VERSION_MAJOR >= 3
static void pwm_init(uint8_t pin, uint8_t, uint32_t freq) { ledcAttach(pin, freq, 8); }
static void pwm_write(uint8_t pin, uint8_t, uint32_t duty) { ledcWrite(pin, duty); }
static void buzz(uint32_t freq) { ledcWriteTone(PIN_BUZZER, freq); }
#else
static void pwm_init(uint8_t pin, uint8_t ch, uint32_t freq) {
    ledcSetup(ch, freq, 8);
    ledcAttachPin(pin, ch);
}
static void pwm_write(uint8_t, uint8_t ch, uint32_t duty) { ledcWrite(ch, duty); }
static void buzz(uint32_t freq) { ledcWriteTone(0, freq); }
#endif

static uint32_t current_freq = UINT32_MAX;
static uint32_t click_until = 0;

void feedback_click(uint32_t now_ms) { click_until = now_ms + 40; }

void feedback_begin() {
    pwm_init(PIN_BUZZER, 0, 2000);
    pwm_init(PIN_LED_R, 1, 5000);
    pwm_init(PIN_LED_G, 2, 5000);
    pwm_init(PIN_LED_B, 3, 5000);
    buzz(0);
    current_freq = 0;
}

static void set_tone(uint32_t f) {
    if (f != current_freq) {
        buzz(f);
        current_freq = f;
    }
}

static void set_led(uint8_t r, uint8_t g, uint8_t b) {
#if LED_COMMON_ANODE
    r = 255 - r; g = 255 - g; b = 255 - b;
#endif
    pwm_write(PIN_LED_R, 1, r);
    pwm_write(PIN_LED_G, 2, g);
    pwm_write(PIN_LED_B, 3, b);
}

void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted) {
    // Alertas são silenciosos (pedido do usuário): só LED e tela. Som só no clique.
    const Alert* a = s.current();
    uint32_t f = (int32_t)(click_until - now_ms) > 0 ? 1800 : 0;
    if (a && a->kind == 'd') {
        set_led(0, 255, 0);
    } else if (a) {
        set_led(255, 80, 0);
    } else if (s.now_state == 'w') {
        float x = (1.0f - cosf(2.0f * (float)M_PI * (now_ms % 3000) / 3000.0f)) / 2.0f;
        set_led(0, 0, (uint8_t)(40 * x));
    } else {
        set_led(0, 0, 0);
    }
    set_tone(muted ? 0 : f);
}
