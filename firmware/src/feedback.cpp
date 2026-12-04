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
static uint32_t beep_freq = 1800;
static bool sound_on = true;
static bool led_on = true;

void feedback_set_sound(bool on) { sound_on = on; }
void feedback_set_led(bool on) { led_on = on; }

void feedback_click(uint32_t now_ms) { feedback_beep(now_ms, 1800, 40); }

void feedback_beep(uint32_t now_ms, uint32_t freq, uint32_t ms) {
    click_until = now_ms + ms;
    beep_freq = freq;
}

void feedback_begin() {
    pwm_init(PIN_BUZZER, 0, 2000);
    pwm_init(PIN_LED_R, 1, 5000);
    pwm_init(PIN_LED_G, 2, 5000);
    pwm_init(PIN_LED_B, 3, 5000);
    buzz(0);
    current_freq = 0;
}

static void set_tone(uint32_t f) {
    if (!sound_on) f = 0;  // Volume desligado nas Configurações
    if (f != current_freq) {
        buzz(f);
        current_freq = f;
    }
}

static void set_led(uint8_t r, uint8_t g, uint8_t b) {
    if (!led_on) r = g = b = 0;  // Luz desligada nas Configurações
#if LED_COMMON_ANODE
    r = 255 - r; g = 255 - g; b = 255 - b;
#endif
    pwm_write(PIN_LED_R, 1, r);
    pwm_write(PIN_LED_G, 2, g);
    pwm_write(PIN_LED_B, 3, b);
}

void feedback_boot(uint32_t t_ms) {
    // 0..2100 ms: roda de cores em 3 trechos de 700 ms; depois apaga
    if (t_ms >= 2100) {
        set_led(0, 0, 0);
    } else {
        uint32_t seg = t_ms / 700, p = (t_ms % 700) * 255 / 700;
        uint8_t up = (uint8_t)p, down = (uint8_t)(255 - p);
        if (seg == 0) set_led(down, up, 0);       // vermelho → verde
        else if (seg == 1) set_led(0, down, up);  // verde → azul
        else set_led(up / 2, 0, down);            // azul → apagando
    }
    set_tone((int32_t)(click_until - millis()) > 0 ? beep_freq : 0);  // só o bipe de clique
}

void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted, bool connected) {
    // Alertas são silenciosos (pedido do usuário): só LED e tela. Som só no clique.
    const Alert* a = s.current();
    uint32_t f = (int32_t)(click_until - now_ms) > 0 ? beep_freq : 0;
    if (!connected) {
        set_led(0, 0, 0);
    } else if (a && a->kind == 'd') {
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
