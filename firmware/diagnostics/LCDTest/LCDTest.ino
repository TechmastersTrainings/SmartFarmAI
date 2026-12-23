/*
 * LCDTest.ino - Standalone 16x2 I2C LCD diagnostic sketch (address 0x27)
 */
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

LiquidCrystal_I2C lcd(0x27, 16, 2);

void setup() {
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print(F("SmartFarmAI LCD"));
  lcd.setCursor(0, 1);
  lcd.print(F("Addr 0x27 OK"));
}

void loop() {}
