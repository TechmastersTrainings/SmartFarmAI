/*
 * SmartFarmUNO.ino
 * Integrated IoT and ML-Driven Smart Farm Monitoring & Wildlife Intrusion Detection System
 * Target Board: Arduino UNO R3 (ATmega328P)
 * Serial Baud: 9600
 *
 * IMPORTANT HARDWARE SAFETY NOTES:
 * - Both 5V relay modules are ACTIVE LOW (LOW = ON, HIGH = OFF).
 * - Relay outputs are initialized HIGH (OFF) before pinMode OUTPUT to prevent startup glitches.
 * - Keep external 5V/12V load power OFF during USB firmware upload.
 * - Do NOT enable ENABLE_GSM_MODEM until exact GSM model (SIM800L vs SIM900),
 *   voltage/current supply (up to 2A peak), and dedicated SoftwareSerial pins are verified.
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>

// Set to 1 ONLY after verifying GSM module model, power supply, and wiring on D7/D8.
#define ENABLE_GSM_MODEM 0

#if ENABLE_GSM_MODEM
#include <SoftwareSerial.h>
#define PIN_GSM_RX 7
#define PIN_GSM_TX 8
// Placeholder only - configure before field deployment, never commit real numbers.
#define FARMER_PHONE_NUMBER "+910000000000"
SoftwareSerial gsmSerial(PIN_GSM_RX, PIN_GSM_TX);
#endif

// ==================== PIN ASSIGNMENTS (PRESERVED) ====================
#define PIN_DHT11       2     // D2: DHT11 temperature & humidity
#define PIN_LDR_DIGITAL 3     // D3: Digital LDR module output
#define PIN_PUMP_RELAY  5     // D5: Pump relay (Active LOW)
#define PIN_BUZZER_RELAY 6    // D6: Buzzer relay (Active LOW)
#define PIN_SOIL_ANALOG A0    // A0: YL-69 soil moisture analog output
// I2C LCD uses A4 (SDA) and A5 (SCL) at address 0x27

// ==================== RELAY POLARITY ====================
#define RELAY_ON  LOW
#define RELAY_OFF HIGH

// ==================== IRRIGATION CALIBRATION & SAFETY ====================
const int SOIL_DRY_REF         = 1020;
const int SOIL_WET_REF         = 376;
const int SOIL_PUMP_ON_THRESH  = 750;   // Raw >= 750 -> Pump ON
const int SOIL_PUMP_OFF_THRESH = 500;   // Raw <= 500 -> Pump OFF
const int SOIL_FAULT_HIGH      = 1021;  // >= 1021 indicates open/disconnected probe
const int SOIL_FAULT_LOW       = 5;     // <= 5 indicates shorted probe
const unsigned long MAX_PUMP_RUNTIME_MS = 10000UL; // 10s safety limit

// ==================== TIMING CONSTANTS ====================
const unsigned long SENSOR_INTERVAL_MS = 2000UL;
const unsigned long LCD_INTERVAL_MS    = 2000UL;
const unsigned long SMS_COOLDOWN_MS    = 60000UL;
const int MAX_BUZZER_DURATION_SEC      = 30;

// ==================== OBJECTS & STATE ====================
#define DHTTYPE DHT11
DHT dht(PIN_DHT11, DHTTYPE);
LiquidCrystal_I2C lcd(0x27, 16, 2);

float lastTempC = 0.0;
float lastHumidity = 0.0;
bool dhtValid = false;
int lastSoilRaw = 500;
int lastLdrDigital = 0;
bool soilFault = false;

bool pumpRequested = false;
bool pumpActive = false;
bool pumpLockout = false;
unsigned long pumpStartMs = 0;

bool buzzerActive = false;
unsigned long buzzerOffMs = 0;

unsigned long lastSensorMs = 0;
unsigned long lastLcdMs = 0;
unsigned long lastSmsMs = 0;

String serialBuffer = "";

// ==================== HELPER FUNCTIONS ====================
void setPumpRelay(bool on) {
  if (on && !pumpLockout && !soilFault) {
    if (!pumpActive) {
      pumpStartMs = millis();
    }
    pumpActive = true;
    digitalWrite(PIN_PUMP_RELAY, RELAY_ON);
  } else {
    pumpActive = false;
    digitalWrite(PIN_PUMP_RELAY, RELAY_OFF);
  }
}

void setBuzzerRelay(bool on, unsigned long durationMs = 5000UL) {
  if (on) {
    buzzerActive = true;
    buzzerOffMs = millis() + durationMs;
    digitalWrite(PIN_BUZZER_RELAY, RELAY_ON);
  } else {
    buzzerActive = false;
    digitalWrite(PIN_BUZZER_RELAY, RELAY_OFF);
  }
}

void readSensors() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (!isnan(t) && !isnan(h)) {
    lastTempC = t;
    lastHumidity = h;
    dhtValid = true;
  } else {
    dhtValid = false;
  }

  lastSoilRaw = analogRead(PIN_SOIL_ANALOG);
  lastLdrDigital = digitalRead(PIN_LDR_DIGITAL);

  // Sensor fault check (e.g. disconnected probe reading ~1022-1023)
  soilFault = (lastSoilRaw >= SOIL_FAULT_HIGH || lastSoilRaw <= SOIL_FAULT_LOW);
}

void updateIrrigationControl() {
  if (pumpLockout || soilFault) {
    pumpRequested = false;
    setPumpRelay(false);
    return;
  }

  // Hysteresis control preserving intermediate state (501..749)
  if (lastSoilRaw >= SOIL_PUMP_ON_THRESH) {
    pumpRequested = true;
  } else if (lastSoilRaw <= SOIL_PUMP_OFF_THRESH) {
    pumpRequested = false;
  }

  setPumpRelay(pumpRequested);

  // Enforce 10-second maximum continuous runtime
  if (pumpActive && (millis() - pumpStartMs >= MAX_PUMP_RUNTIME_MS)) {
    pumpLockout = true;
    pumpRequested = false;
    setPumpRelay(false);
    Serial.println(F("EVENT:PUMP_LOCKOUT_TRIGGERED"));
  }
}

void updateLcdDisplay() {
  lcd.clear();
  lcd.setCursor(0, 0);
  if (buzzerActive) {
    lcd.print(F("ALERT: ELEPHANT!"));
  } else if (dhtValid) {
    lcd.print(F("T:"));
    lcd.print((int)lastTempC);
    lcd.print(F("C H:"));
    lcd.print((int)lastHumidity);
    lcd.print(F("%"));
  } else {
    lcd.print(F("DHT11: FAULT"));
  }

  lcd.setCursor(0, 1);
  lcd.print(F("S:"));
  lcd.print(lastSoilRaw);
  lcd.print(F(" P:"));
  if (pumpLockout) {
    lcd.print(F("LCK"));
  } else if (soilFault) {
    lcd.print(F("FLT"));
  } else {
    lcd.print(pumpActive ? F("ON") : F("OFF"));
  }
}

void sendStatusLine() {
  Serial.print(F("STATUS:T="));
  Serial.print(dhtValid ? String(lastTempC, 1) : F("ERR"));
  Serial.print(F(",H="));
  Serial.print(dhtValid ? String(lastHumidity, 1) : F("ERR"));
  Serial.print(F(",SOIL="));
  Serial.print(lastSoilRaw);
  Serial.print(F(",LDR="));
  Serial.print(lastLdrDigital);
  Serial.print(F(",PUMP="));
  if (pumpLockout) {
    Serial.print(F("LOCKOUT"));
  } else if (soilFault) {
    Serial.print(F("FAULT"));
  } else {
    Serial.print(pumpActive ? F("ON") : F("OFF"));
  }
  Serial.print(F(",BUZZER="));
  Serial.print(buzzerActive ? F("ON") : F("OFF"));
  Serial.print(F(",ALARM="));
  Serial.println(buzzerActive ? F("ACTIVE") : F("IDLE"));
}

#if ENABLE_GSM_MODEM
void gsmSendSms(const String& message) {
  unsigned long now = millis();
  if (now - lastSmsMs < SMS_COOLDOWN_MS) {
    return;
  }
  lastSmsMs = now;
  gsmSerial.println(F("AT+CMGF=1"));
  delay(200);
  gsmSerial.print(F("AT+CMGS=\""));
  gsmSerial.print(F(FARMER_PHONE_NUMBER));
  gsmSerial.println(F("\""));
  delay(200);
  gsmSerial.print(message);
  delay(100);
  gsmSerial.write(26); // Ctrl+Z
}

void pollGsmCommands() {
  static String gsmLine = "";
  while (gsmSerial.available()) {
    char c = (char)gsmSerial.read();
    if (c == '\n') {
      gsmLine.trim();
      if (gsmLine == "1") {
        String msg = "SmartFarm T:" + String(lastTempC, 1) + "C H:" + String(lastHumidity, 1) +
                     "% Soil:" + String(lastSoilRaw) + " LDR:" + String(lastLdrDigital);
        gsmSendSms(msg);
      }
      gsmLine = "";
    } else if (c != '\r' && gsmLine.length() < 64) {
      gsmLine += c;
    }
  }
}
#endif

void handleSerialCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == F("PING")) {
    Serial.println(F("ACK:PONG"));
  } else if (cmd == F("STATUS")) {
    sendStatusLine();
  } else if (cmd.startsWith(F("ALERT:ELEPHANT:"))) {
    int durSec = cmd.substring(15).toInt();
    if (durSec < 1 || durSec > MAX_BUZZER_DURATION_SEC) {
      Serial.println(F("ERR:BAD_ALERT_DURATION"));
      return;
    }
    setBuzzerRelay(true, (unsigned long)durSec * 1000UL);
    Serial.print(F("ACK:ALERT_ON:"));
    Serial.println(durSec);
#if ENABLE_GSM_MODEM
    gsmSendSms("ALERT: Elephant detected near farm!");
#endif
  } else if (cmd == F("CLEAR_ALERT")) {
    setBuzzerRelay(false);
    Serial.println(F("ACK:ALERT_CLEARED"));
  } else if (cmd == F("RESET_PUMP_LOCKOUT") || cmd == F("RESET")) {
    pumpLockout = false;
    pumpRequested = false;
    setPumpRelay(false);
    Serial.println(F("ACK:LOCKOUT_CLEARED"));
  } else if (cmd == F("SIM_SMS_1")) {
    Serial.print(F("ACK:SMS_1:"));
    sendStatusLine();
  } else {
    Serial.print(F("ERR:UNKNOWN_CMD:"));
    Serial.println(cmd);
  }
}

void pollUsbSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      handleSerialCommand(serialBuffer);
      serialBuffer = "";
    } else if (c != '\r') {
      if (serialBuffer.length() < 64) {
        serialBuffer += c;
      }
    }
  }
}

// ==================== ARDUINO SETUP & LOOP ====================
void setup() {
  // Fail-safe: force both active-LOW relays OFF before configuring OUTPUT mode
  digitalWrite(PIN_PUMP_RELAY, RELAY_OFF);
  digitalWrite(PIN_BUZZER_RELAY, RELAY_OFF);
  pinMode(PIN_PUMP_RELAY, OUTPUT);
  pinMode(PIN_BUZZER_RELAY, OUTPUT);
  digitalWrite(PIN_PUMP_RELAY, RELAY_OFF);
  digitalWrite(PIN_BUZZER_RELAY, RELAY_OFF);

  pinMode(PIN_LDR_DIGITAL, INPUT);

  Serial.begin(9600);
  dht.begin();
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print(F("SmartFarmAI Init"));

#if ENABLE_GSM_MODEM
  gsmSerial.begin(9600);
#endif

  readSensors();
  Serial.println(F("READY:SMARTFARM_UNO"));
}

void loop() {
  unsigned long now = millis();

  pollUsbSerial();

#if ENABLE_GSM_MODEM
  pollGsmCommands();
#endif

  // Bounded buzzer timeout
  if (buzzerActive && (long)(now - buzzerOffMs) >= 0) {
    setBuzzerRelay(false);
    Serial.println(F("EVENT:BUZZER_TIMEOUT_OFF"));
  }

  // Periodic sensor acquisition & irrigation check
  if (now - lastSensorMs >= SENSOR_INTERVAL_MS) {
    lastSensorMs = now;
    readSensors();
    updateIrrigationControl();
  }

  // Periodic LCD update
  if (now - lastLcdMs >= LCD_INTERVAL_MS) {
    lastLcdMs = now;
    updateLcdDisplay();
  }
}
