# Ligação na protoboard

Tudo com o ESP32 **desligado da USB**.

| Peça | Pino da peça | Vai em |
|---|---|---|
| OLED 0,96" | VCC | 3V3 |
| | GND | GND |
| | SDA | GPIO 21 |
| | SCL | GPIO 22 |
| Botão (tecla) | uma perna | GPIO 4 |
| | perna do outro lado | GND |
| Buzzer **passivo** | + (perna maior / marcado +) | GPIO 25 |
| | − | GND |
| LED RGB | R | resistor 220 Ω → GPIO 26 |
| | G | resistor 220 Ω → GPIO 27 |
| | B | resistor 220 Ω → GPIO 14 |
| | pino comum (a perna mais longa) | GND *ou* 3V3 (veja abaixo) |

## Qual buzzer?

O kit tem dois. O **passivo** normalmente não tem adesivo em cima e dá pra ver a placa verde por baixo. O ativo vem com um adesivo e é todo fechado embaixo. Use o passivo: é ele que toca notas diferentes.

## LED RGB: catodo ou anodo comum?

1. Ligue o pino comum no **GND** e grave o firmware.
2. Se o LED acender verde no alerta de teste, está certo (catodo comum).
3. Se nada acender, troque o pino comum pro **3V3**, mude `LED_COMMON_ANODE` para `1` em `firmware/include/config.h` e grave de novo.

## Botão de 4 pernas

As pernas dos dois lados opostos já estão ligadas entre si. Use duas pernas na **diagonal**, assim não tem como errar.
