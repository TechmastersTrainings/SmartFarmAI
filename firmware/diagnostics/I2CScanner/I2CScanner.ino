/*
 * I2CScanner.ino - Standalone I2C bus scanner for Arduino UNO (A4=SDA, A5=SCL)
 * Use to verify JHD 162A 16x2 I2C LCD address (expected 0x27 or 0x3F).
 */
#include <Wire.h>

void setup() {
  Wire.begin();
  Serial.begin(9600);
  Serial.println(F("I2C Scanner Ready"));
}

void loop() {
  byte count = 0;
  for (byte addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print(F("Found I2C device at 0x"));
      if (addr < 16) Serial.print('0');
      Serial.println(addr, HEX);
      count++;
    }
  }
  if (count == 0) {
    Serial.println(F("No I2C devices found"));
  }
  delay(3000);
}
