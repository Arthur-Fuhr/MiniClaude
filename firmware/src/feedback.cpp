#include "feedback.h"

#include <Arduino.h>
#include <math.h>

#include "anim.h"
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
static uint8_t led_level = 255;  // Luz das Configurações (0 = apagado)
static bool mic_off = false;

void feedback_set_sound(bool on) { sound_on = on; }
void feedback_set_led(uint8_t level) { led_level = level; }
void feedback_set_mic_off(bool off) { mic_off = off; }

static bool perm_on = false;
void feedback_set_perm(bool on) { perm_on = on; }

static bool song_on = false;
static uint32_t song_freq = 0;
static uint8_t song_r = 0, song_g = 0, song_b = 0;
void feedback_set_song(bool on, uint32_t freq, uint8_t r, uint8_t g, uint8_t b) {
    song_on = on;
    song_freq = freq;
    song_r = r;
    song_g = g;
    song_b = b;
}

static bool tm_soon = false, tm_presence = false;
static uint8_t tm_r = 0, tm_g = 0, tm_b = 0;
void feedback_set_teams(bool soon, bool presence, uint8_t r, uint8_t g, uint8_t b) {
    tm_soon = soon;
    tm_presence = presence;
    tm_r = r;
    tm_g = g;
    tm_b = b;
}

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
    // Luz das Configurações: escala todas as cores (Desligada = 0)
    r = (uint8_t)((uint16_t)r * led_level / 255);
    g = (uint8_t)((uint16_t)g * led_level / 255);
    b = (uint8_t)((uint16_t)b * led_level / 255);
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

static uint32_t renew_start = 0;
static bool renew_on = false;

void feedback_renew(uint32_t now_ms) {
    renew_start = now_ms;
    renew_on = true;
}

// "Renovou": três notas subindo (dó-mi-sol), diferente do bipe de clique e do fim de jogo.
static uint32_t renew_tone(uint32_t now_ms) {
    if (!renew_on) return 0;
    uint32_t t = now_ms - renew_start;
    if (t < 110) return 1047;
    if (t < 220) return 1319;
    if (t < 400) return 1568;
    renew_on = false;
    return 0;
}

static uint32_t meeting_start = 0;
static bool meeting_on = false;

void feedback_meeting(uint32_t now_ms) {
    meeting_start = now_ms;
    meeting_on = true;
}

// "Reunião daqui a pouco": duas notas descendo, repetidas (sol-mi, sol-mi).
static uint32_t meeting_tone(uint32_t now_ms) {
    if (!meeting_on) return 0;
    uint32_t t = now_ms - meeting_start;
    if (t >= 900) {
        meeting_on = false;
        return 0;
    }
    uint32_t k = t % 450;
    return k < 150 ? 1568 : k < 300 ? 1319 : 0;
}

static Cs2Overlay bomb_ov = Cs2Overlay::None;
static Cs2Overlay bomb_prev = Cs2Overlay::None;
static uint32_t bomb_left = 0;
static bool bomb_quiet = false;
static uint32_t bomb_next_beep = 0;  // quando toca o próximo bip
static uint32_t bomb_beep_at = 0;    // quando tocou o último
static uint32_t bomb_ov_start = 0;   // quando a tela atual (desarmada/explodiu) começou

void feedback_set_bomb(Cs2Overlay ov, uint32_t left_ms, bool quiet) {
    bomb_ov = ov;
    bomb_left = left_ms;
    bomb_quiet = quiet;
}

// Bomba: bip curto que acelera e LED vermelho piscando junto; desarmada = verde e duas
// notinhas; explodiu = vermelho e um som grave. Devolve a frequência a tocar (0 = nada).
static uint32_t bomb_feedback(uint32_t now_ms) {
    if (bomb_ov != bomb_prev) {
        bomb_prev = bomb_ov;
        bomb_ov_start = now_ms;
        bomb_next_beep = now_ms;
    }
    uint32_t t = now_ms - bomb_ov_start;
    uint32_t f = 0;
    switch (bomb_ov) {
        case Cs2Overlay::Planted: {
            if ((int32_t)(now_ms - bomb_next_beep) >= 0 && bomb_left > 0) {
                bomb_beep_at = now_ms;
                bomb_next_beep = now_ms + cs2_beep_period_ms(bomb_left);
            }
            bool on = now_ms - bomb_beep_at < 90;
            set_led(on ? 255 : 25, 0, 0);
            if (on) f = bomb_left < 10000 ? 3400 : 2900;
            break;
        }
        case Cs2Overlay::Defused:
            set_led(0, 255, 0);
            f = t < 120 ? 1568 : t < 300 ? 2093 : 0;
            break;
        case Cs2Overlay::Exploded: {
            bool on = (now_ms / 150) % 2 == 0;
            set_led(on ? 255 : 0, on ? 40 : 0, 0);
            f = t < 600 ? 180 : 0;
            break;
        }
        default:
            break;
    }
    return bomb_quiet ? 0 : f;
}

void feedback_update(const DeviceState& s, uint32_t now_ms, bool muted, bool connected,
                     bool alert_led) {
    if (bomb_ov != Cs2Overlay::None || bomb_prev != Cs2Overlay::None) {
        uint32_t f = bomb_feedback(now_ms);
        if (bomb_ov != Cs2Overlay::None) {
            if ((int32_t)(click_until - now_ms) > 0) f = beep_freq;  // o clique ainda bipa
            set_tone(muted ? 0 : f);
            return;
        }
    }
    // Alertas são silenciosos (pedido do usuário): só LED e tela.
    const Alert* a = alert_led ? s.current() : nullptr;
    uint32_t f = (int32_t)(click_until - now_ms) > 0 ? beep_freq : renew_tone(now_ms);
    if (!f) f = meeting_tone(now_ms);
    if (song_on && (int32_t)(click_until - now_ms) <= 0) f = song_freq;  // o clique ainda bipa
    if (!connected) {
        set_led(0, 0, 0);
    } else if (perm_on) {
        bool on = (now_ms / 250) % 2 == 0;  // pedido de permissão: laranja piscando rápido
        set_led(on ? 255 : 0, on ? 80 : 0, 0);
    } else if (a && a->kind == 'd') {
        bool on = (now_ms / 500) % 2 == 0;  // "pronto": verde piscando
        set_led(0, on ? 255 : 0, 0);
    } else if (a) {
        set_led(255, 80, 0);
    } else if (song_on) {
        set_led(song_r, song_g, song_b);  // musiquinha: cor da festa trocando no ritmo
    } else if (tm_soon) {
        bool on = (now_ms / 400) % 2 == 0;  // reunião do Teams daqui a pouco: roxo piscando
        set_led(on ? 140 : 0, 0, on ? 255 : 0);
    } else if (mic_off) {
        set_led(150, 0, 0);  // mudo no Discord/Teams: vermelho firme (o do limite é bem fraquinho)
    } else if (tm_presence) {
        set_led(tm_r / 2, tm_g / 2, tm_b / 2);  // app Teams aberto: cor do status
    } else {
        // parado: cor do limite (azul / amarelo / vermelho) fraquinha;
        // trabalhando: a mesma cor "respirando"
        uint8_t r, g, b;
        limit_color(s.h5, s.wk, r, g, b);
        float k = 0.12f;
        if (s.now_state == 'w') {
            float x = (1.0f - cosf(2.0f * (float)M_PI * (now_ms % 3000) / 3000.0f)) / 2.0f;
            k = 0.04f + 0.2f * x;
        }
        set_led((uint8_t)(r * k), (uint8_t)(g * k), (uint8_t)(b * k));
    }
    set_tone(muted ? 0 : f);
}
