# Firmware

`main.ino` is an integration sketch for the documented Arduino Uno + MQ135 analog sensor + SSD1306 I2C OLED setup. It reads the MQ135 analog output on A0, updates the OLED, and sends one serial reading per second at 9600 baud.

## Before uploading

1. Confirm that your board is an Arduino Uno (or a compatible 10-bit ADC board).
2. Confirm MQ135 AOUT is connected to A0, with common GND.
3. Confirm the OLED is an SSD1306 I2C module connected to SDA/A4 and SCL/A5 on Uno.
4. Confirm the OLED I2C address (the sketch defaults to `0x3C`; some modules use `0x3D`).
5. Check the OLED module's own voltage specification before connecting VCC. The project materials disagree about 3.3 V versus 5 V, so do not assume either rail.
6. Install **Adafruit GFX Library** and **Adafruit SSD1306** in Arduino IDE.

The sketch does not use a DHT11. The circuit diagram depicts one, but its presence in the hardware photograph/build has not been established and the dashboard has no temperature/humidity fields. Add DHT11 support only after confirming that the sensor is physically part of the build and documenting its pin/wiring.

## Serial contract

- Baud rate: `9600`
- One line per sample: `AQI:<raw ADC count>` (for example, `AQI:143`)
- Sample interval: 1 second
- Value: raw `analogRead(A0)` count, 0–1023 on Arduino Uno

The `AQI:` prefix is retained for compatibility with the existing dashboard parser. The numeric value is **not** an official AQI or a calibrated gas concentration. The Good/Moderate/Poor labels use project-defined raw ADC thresholds (300 and 350), not validated environmental thresholds.

## Upload and test

Open `main.ino` in Arduino IDE, select the correct board and port, compile, and upload. Open Serial Monitor at 9600 baud to confirm lines arrive. Close Serial Monitor before connecting the browser dashboard because the serial port cannot normally be shared. Use desktop Chrome or Edge for Web Serial; Safari does not support the dashboard's live serial connection.

This sketch was prepared from the repository's documented hardware assumptions. Verify the physical module variants and wiring before powering or uploading.
