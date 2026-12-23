/*
 * SmartFarmUNO.ino (v1.1.0)
 * Integrated IoT and ML-Driven Smart Farm Monitoring & Wildlife Intrusion Detection System
 * Target Board: Arduino UNO R3 (ATmega328P)
 * Serial Baud: 9600
 *
 * SAFETY & DESIGN NOTES:
 * - Both 5V relay modules are ACTIVE LOW (LOW = ON, HIGH = OFF).
 * - Relay pins are initialized HIGH (OFF) before pinMode OUTPUT.
 * - Pump defaults to DISARMED on every boot/reset; explicit ARM_PUMP required.
 * - 10-second maximum pump runtime is enforced on every loop() iteration (independent of 2s sensor interval).
 * - Raw soil readings >= 1021 are handled conservatively (labeled SATURATED/OPEN; never assumed definitively dry)
 *   and prevent automatic pump activation until physical sensor diagnosis is completed.
 * - GSM remains disabled (#define ENABLE_GSM_MODEM 0) pending physical module/power/wiring verification.
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>

#define FIRMWARE_VERSION "1.1.0"
#define ENABLE_GSM_MODEM 0

#if ENABLE_GSM_MODEM
#include <SoftwareSerial.h>
#define PIN_GSM_RX 7
#define PIN_GSM_TX 8
#define FARMER_PHONE_NUMBER "+910000000000"
SoftwareSerial gsmSerial(PIN_GSM_RX, PIN_GSM_TX);
#endif

// ==================== PIN ASSIGNMENTS (PRESERVED) ====================
#define PIN_DHT11        2
#define PIN_LDR_DIGITAL  3
#define PIN_PUMP_RELAY   5
#define PIN_BUZZER_RELAY 6
#define PIN_SOIL_ANALOG  A0
// I2C LCD on A4 (SDA), A5 (SCL) at 0x27

#define RELAY_ON  LOW
#define RELAY_OFF HIGH

// ==================== CALIBRATION & SAFETY CONSTANTS ====================
const int SOIL_DRY_REF         = 1020;
const int SOIL_WET_REF         = 376;
const int SOIL_PUMP_ON_THRESH  = 750;
const int SOIL_PUMP_OFF_THRESH = 500;
const int SOIL_SAT_HIGH        = 1021;
const int SOIL_SAT_LOW         = 5;
const unsigned long MAX_PUMP_RUNTIME_MS = 10000UL;
const unsigned long SENSOR_INTERVAL_MS  = 2000UL;
const unsigned long LCD_INTERVAL_MS     = 2000UL;
const unsigned long ALERT_COOLDOWN_MS   = 15000UL;
const unsigned long SMS_COOLDOWN_MS     = 60000UL;
const int MAX_BUZZER_DURATION_SEC       = 30;
const int MAX_SERIAL_CMD_LEN            = 64;

#define DHTTYPE DHT11
DHT dht(PIN_DHT11, DHTTYPE);
LiquidCrystal_I2C lcd(0x27, 16, 2);

float lastTempC = 0.0;
float lastHumidity = 0.0;
bool dhtValid = false;

int lastSoilRaw = 500;
int soilMinRaw = 1023;
int soilMaxRaw = 0;
bool soilAmbiguous = false;
int lastLdrDigital = 0;

bool pumpArmed = false;      // Explicit arming required; safe DISARMED default on reset
bool pumpRequested = false;  // Desired state from hysteresis
bool pumpActive = false;     // Actual relay output state
bool pumpLockout = false;
unsigned long pumpStartMs = 0;

bool buzzerActive = false;
unsigned long buzzerOffMs = 0;
unsigned long lastAlertTriggerMs = 0;
bool hasAlertedOnce = false;

unsigned long lastSensorMs = 0;
unsigned long lastLcdMs = 0;
unsigned long lastSmsMs = 0;

char serialBuf[MAX_SERIAL_CMD_LEN + 1];
uint8_t serialBufIdx = 0;
bool serialOverflow = false;

// ==================== ACTUATOR HELPERS ====================
void applyPumpRelay(bool on) {
  if (on && pumpArmed && !pumpLockout && !soilAmbiguous) {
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

void setBuzzerRelay(bool on, unsigned long durationMs) {
  if (on) {
    buzzerActive = true;
    buzzerOffMs = millis() + durationMs;
    digitalWrite(PIN_BUZZER_RELAY, RELAY_ON);
  } else {
    buzzerActive = false;
    digitalWrite(PIN_BUZZER_RELAY, RELAY_OFF);
  }
}

int computeSoilPercent(int raw) {
  long pct = (long)(SOIL_DRY_REF - raw) * 100L / (long)(SOIL_DRY_REF - SOIL_WET_REF);
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return (int)pct;
}

// ==================== SENSOR & IRRIGATION ====================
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
  if (lastSoilRaw < soilMinRaw) soilMinRaw = lastSoilRaw;
  if (lastSoilRaw > soilMaxRaw) soilMaxRaw = lastSoilRaw;

  lastLdrDigital = digitalRead(PIN_LDR_DIGITAL);
  soilAmbiguous = (lastSoilRaw >= SOIL_SAT_HIGH || lastSoilRaw <= SOIL_SAT_LOW);
}

void updateIrrigationLogic() {
  if (!pumpArmed || pumpLockout || soilAmbiguous) {
    pumpRequested = false;
    applyPumpRelay(false);
    return;
  }

  if (lastSoilRaw >= SOIL_PUMP_ON_THRESH) {
    pumpRequested = true;
  } else if (lastSoilRaw <= SOIL_PUMP_OFF_THRESH) {
    pumpRequested = false;
  }
  applyPumpRelay(pumpRequested);
}

void enforcePumpTimeout() {
  if (pumpActive && (unsigned long)(millis() - pumpStartMs) >= MAX_PUMP_RUNTIME_MS) {
    pumpLockout = true;
    pumpRequested = false;
    applyPumpRelay(false);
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
    lcd.print(F("DHT11: NO DATA"));
  }

  lcd.setCursor(0, 1);
  lcd.print(F("S:"));
  lcd.print(lastSoilRaw);
  lcd.print(F(" "));
  if (pumpLockout) {
    lcd.print(F("P:LCK"));
  } else if (!pumpArmed) {
    lcd.print(F("P:DIS"));
  } else if (soilAmbiguous) {
    lcd.print(F("P:CHK"));
  } else {
    lcd.print(pumpActive ? F("P:ON") : F("P:OFF"));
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
  Serial.print(F(",ARMED="));
  Serial.print(pumpArmed ? 1 : 0);
  Serial.print(F(",PUMP="));
  if (pumpLockout) {
    Serial.print(F("LOCKOUT"));
  } else if (soilAmbiguous) {
    Serial.print(F("CHECK_SENSOR"));
  } else {
    Serial.print(pumpActive ? F("ON") : F("OFF"));
  }
  Serial.print(F(",BUZZER="));
  Serial.print(buzzerActive ? F("ON") : F("OFF"));
  Serial.print(F(",ALARM="));
  Serial.println(buzzerActive ? F("ACTIVE") : F("IDLE"));
}

void sendSensorsLine() {
  Serial.print(F("SENSORS:T="));
  Serial.print(dhtValid ? String(lastTempC, 1) : F("ERR"));
  Serial.print(F(",H="));
  Serial.print(dhtValid ? String(lastHumidity, 1) : F("ERR"));
  Serial.print(F(",SOIL="));
  Serial.print(lastSoilRaw);
  Serial.print(F(",SOIL_PCT="));
  Serial.print(computeSoilPercent(lastSoilRaw));
  Serial.print(F(",LDR="));
  Serial.println(lastLdrDigital);
}

void sendSoilDiagLine() {
  Serial.print(F("DIAG_SOIL:RAW="));
  Serial.print(lastSoilRaw);
  Serial.print(F(",PCT="));
  Serial.print(computeSoilPercent(lastSoilRaw));
  Serial.print(F(",MIN="));
  Serial.print(soilMinRaw);
  Serial.print(F(",MAX="));
  Serial.print(soilMaxRaw);
  Serial.print(F(",SAT="));
  Serial.print(soilAmbiguous ? 1 : 0);
  Serial.print(F(",ARMED="));
  Serial.print(pumpArmed ? 1 : 0);
  Serial.print(F(",LOCKOUT="));
  Serial.println(pumpLockout ? 1 : 0);
}

#if ENABLE_GSM_MODEM
void gsmSendSms(const String& message) {
  unsigned long now = millis();
  if (now - lastSmsMs < SMS_COOLDOWN_MS) return;
  lastSmsMs = now;
  gsmSerial.println(F("AT+CMGF=1"));
  delay(200);
  gsmSerial.print(F("AT+CMGS=\""));
  gsmSerial.print(F(FARMER_PHONE_NUMBER));
  gsmSerial.println(F("\""));
  delay(200);
  gsmSerial.print(message);
  delay(100);
  gsmSerial.write(26);
}
#endif

void handleSerialCommand(const char* rawCmd) {
  String cmd = String(rawCmd);
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == F("PING")) {
    Serial.println(F("ACK:PONG"));
  } else if (cmd == F("VERSION")) {
    Serial.print(F("VERSION:SmartFarmUNO:"));
    Serial.println(F(FIRMWARE_VERSION));
  } else if (cmd == F("STATUS")) {
    sendStatusLine();
  } else if (cmd == F("GET_SENSORS")) {
    sendSensorsLine();
  } else if (cmd == F("DIAG_SOIL")) {
    sendSoilDiagLine();
  } else if (cmd == F("ARM_PUMP")) {
    pumpArmed = true;
    Serial.println(F("ACK:PUMP_ARMED"));
  } else if (cmd == F("DISARM_PUMP")) {
    pumpArmed = false;
    pumpRequested = false;
    applyPumpRelay(false);
    Serial.println(F("ACK:PUMP_DISARMED"));
  } else if (cmd == F("STOP_PUMP")) {
    pumpArmed = false;
    pumpRequested = false;
    applyPumpRelay(false);
    Serial.println(F("ACK:PUMP_STOPPED"));
  } else if (cmd == F("RESET_PUMP_LOCKOUT") || cmd == F("RESET")) {
    pumpLockout = false;
    pumpRequested = false;
    applyPumpRelay(false);
    Serial.println(F("ACK:LOCKOUT_CLEARED"));
  } else if (cmd.startsWith(F("ELEPHANT_ALERT:")) || cmd.startsWith(F("ALERT:ELEPHANT:"))) {
    int colonIdx = cmd.lastIndexOf(':');
    int durSec = cmd.substring(colonIdx + 1).toInt();
    if (durSec < 1 || durSec > MAX_BUZZER_DURATION_SEC) {
      Serial.println(F("ERR:BAD_ALERT_DURATION"));
      return;
    }
    unsigned long now = millis();
    if (hasAlertedOnce && (unsigned long)(now - lastAlertTriggerMs) < ALERT_COOLDOWN_MS && !buzzerActive) {
      Serial.println(F("ACK:ALERT_COOLDOWN"));
      return;
    }
    hasAlertedOnce = true;
    lastAlertTriggerMs = now;
    setBuzzerRelay(true, (unsigned long)durSec * 1000UL);
    Serial.print(F("ACK:ALERT_ON:"));
    Serial.println(durSec);
  } else if (cmd == F("CLEAR_ALERT")) {
    setBuzzerRelay(false, 0);
    Serial.println(F("ACK:ALERT_CLEARED"));
  } else if (cmd == F("SIM_SMS_1")) {
    Serial.print(F("ACK:SMS_1:"));
    sendSensorsLine();
  } else {
    Serial.print(F("ERR:UNKNOWN_CMD:"));
    Serial.println(cmd);
  }
}

void pollUsbSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      if (serialOverflow) {
        serialOverflow = false;
        serialBufIdx = 0;
        Serial.println(F("ERR:CMD_TOO_LONG"));
      } else {
        serialBuf[serialBufIdx] = '\0';
        handleSerialCommand(serialBuf);
        serialBufIdx = 0;
      }
    } else if (c != '\r') {
      if (serialBufIdx < MAX_SERIAL_CMD_LEN) {
        serialBuf[serialBufIdx++] = c;
      } else {
        serialOverflow = true;
      }
    }
  }
}

void setup() {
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
  lcd.print(F("SmartFarmAI v1.1"));

#if ENABLE_GSM_MODEM
  gsmSerial.begin(9600);
#endif

  readSensors();
  Serial.println(F("READY:SMARTFARM_UNO"));
}

void loop() {
  unsigned long now = millis();

  pollUsbSerial();
  enforcePumpTimeout();

  if (buzzerActive && (long)(now - buzzerOffMs) >= 0) {
    setBuzzerRelay(false, 0);
    Serial.println(F("EVENT:BUZZER_TIMEOUT_OFF"));
  }

  if ((unsigned long)(now - lastSensorMs) >= SENSOR_INTERVAL_MS) {
    lastSensorMs = now;
    readSensors();
    updateIrrigationLogic();
  }

  if ((unsigned long)(now - lastLcdMs) >= LCD_INTERVAL_MS) {
    lastLcdMs = now;
    updateLcdDisplay();
  }
}
