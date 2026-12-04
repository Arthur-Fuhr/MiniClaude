#include <Arduino.h>
#include <U8g2lib.h>
#include <Wire.h>

#include "button.h"
#include "config.h"
#include "device_state.h"
#include "feedback.h"
#include "ui.h"

static U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE, PIN_SCL, PIN_SDA);
static DeviceState state;
static Button button;

static char line[512];
static size_t line_len = 0;
static bool line_overflow = false;

static bool muted = false;
static uint32_t muted_at = 0;
static uint32_t last_draw = 0;
static uint8_t screen = SCREEN_USO;

static void read_serial(uint32_t now) {
    while (Serial.available()) {
        char c = (char)Serial.read();
        if (c == '\n') {
            if (!line_overflow && line_len) {
                line[line_len] = '\0';
                state.apply(line, now);
            }
            line_len = 0;
            line_overflow = false;
        } else if (c != '\r') {
            if (line_len < sizeof(line) - 1) line[line_len++] = c;
            else line_overflow = true;  // linha grande demais: descarta inteira
        }
    }
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    pinMode(PIN_BUTTON, INPUT_PULLUP);
    feedback_begin();
    oled.begin();
    oled.setContrast(160);
    Serial.println("{\"t\":\"hello\",\"fw\":\"" FW_VERSION "\"}");
}

void loop() {
    uint32_t now = millis();
    read_serial(now);

    switch (button.update(now, digitalRead(PIN_BUTTON) == LOW)) {
        case ButtonEvent::Short:
            feedback_click(now);
            if (state.current()) {
                state.ack();
                Serial.println("{\"t\":\"ack\"}");
            } else {
                screen = (screen + 1) % SCREEN_COUNT;  // Uso → Sessões → Agora → Ritmo
            }
            break;
        case ButtonEvent::Long:
            feedback_click(now);
            muted = !muted;
            muted_at = now;
            break;
        default:
            break;
    }
    if (muted && now - muted_at > MUTE_MS) muted = false;

    feedback_update(state, now, muted);

    if (now - last_draw >= 50) {
        last_draw = now;
        ui_draw(oled, state, now, muted, (now / 500) % 2 == 1, screen);  // só o alerta de espera pisca
    }
}
