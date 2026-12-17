/*
  MQ135 Air Quality Monitoring System
  Arduino Uno + MQ135 analog output + SSD1306 I2C OLED

  IMPORTANT:
  - This is an integration sketch prepared from the project's documented
    hardware assumptions. Verify the actual OLED model, I2C address and wiring
    before uploading it to your board.
  - The sketch reports RAW ADC counts (0-1023), not calibrated PPM or official AQI.
  - DHT11 is not used by this sketch because its presence in the actual build
    has not been confirmed.

  Required Arduino libraries:
  - Adafruit GFX Library
  - Adafruit SSD1306
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
#define OLED_I2C_ADDRESS 0x3C  // Change to 0x3D if your module uses that address.

const uint8_t MQ135_PIN = A0;
const unsigned long SAMPLE_INTERVAL_MS = 1000;
const int THRESH_MODERATE = 300;
const int THRESH_POOR = 350;

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
unsigned long lastSampleTime = 0;
bool oledAvailable = false;

const char* airCategory(int rawAdc) {
  if (rawAdc >= THRESH_POOR) return "Poor";
  if (rawAdc >= THRESH_MODERATE) return "Moderate";
  return "Good";
}

void showOnOled(int rawAdc) {
  if (!oledAvailable) return;

  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.println(F("Air Quality Monitor"));
  display.drawLine(0, 12, SCREEN_WIDTH - 1, 12, SSD1306_WHITE);

  display.setTextSize(2);
  display.setCursor(0, 20);
  display.print(F("ADC: "));
  display.println(rawAdc);

  display.setTextSize(1);
  display.setCursor(0, 48);
  display.print(F("Status: "));
  display.println(airCategory(rawAdc));
  display.display();
}

void setup() {
  Serial.begin(9600);
  pinMode(MQ135_PIN, INPUT);

  oledAvailable = display.begin(SSD1306_SWITCHCAPVCC, OLED_I2C_ADDRESS);
  if (oledAvailable) {
    display.clearDisplay();
    display.setTextColor(SSD1306_WHITE);
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println(F("MQ135 Monitor"));
    display.println(F("Starting..."));
    display.display();
  }

  Serial.println(F("MQ135 Air Quality Monitor starting"));
}

void loop() {
  const unsigned long now = millis();
  if (now - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = now;

    const int rawAdc = analogRead(MQ135_PIN);

    // Dashboard parser accepts AQI:<number>; the number is raw ADC, not AQI.
    Serial.print(F("AQI:"));
    Serial.println(rawAdc);

    showOnOled(rawAdc);
  }
}
