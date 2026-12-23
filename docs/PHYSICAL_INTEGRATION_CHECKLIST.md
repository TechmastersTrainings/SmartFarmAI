# Supervised Physical Hardware Integration Checklist

> [!CAUTION]
> Keep the external 5 V 1 A adapter **OFF** and both relay `COM` power-feed wires **disconnected and isolated** until Steps 1–4 are verified.

## 1. Pre-Upload & Firmware Verification
- [ ] Confirm external 5 V 1 A adapter is **OFF**.
- [ ] Connect Arduino UNO via USB to the target Windows PC and identify the COM port (install CH340 driver if needed).
- [ ] Upload `firmware/diagnostics/I2CScanner/I2CScanner.ino` via Arduino IDE; open Serial Monitor at `9600` baud and confirm I2C LCD address (`0x27` or `0x3F`).
- [ ] Upload `firmware/diagnostics/LCDTest/LCDTest.ino` (adjusting contrast potentiometer on the I2C backpack if screen is dark) and confirm `SmartFarmAI LCD / Addr 0x27 OK` is visible.
- [ ] Upload `firmware/SmartFarmUNO/SmartFarmUNO.ino` (`ENABLE_GSM_MODEM 0` preserved).

## 2. Soil Moisture Sensor (`~1022`) Diagnosis
- [ ] Run `DIAG_SOIL` in Serial Monitor (`9600` baud) with probe in air (dry) and in a cup of water (wet).
- [ ] Inspect YL-69 probe electrodes for corrosion and verify `A0`, `VCC`, `GND` continuity to YL-38 comparator board.
- [ ] Confirm `RAW` drops from `~1020` (dry) toward `~376` (wet) before arming irrigation.

## 3. Relay & Load Safety Verification
- [ ] With relay `COM` wires still isolated, send `ARM_PUMP` / `DISARM_PUMP` and `ELEPHANT_ALERT:3` / `CLEAR_ALERT` over Serial Monitor; verify relay LEDs toggle cleanly (`LOW = ON`, `HIGH = OFF`).
- [ ] Verify DC water pump and 2-pin buzzer voltage and current ratings against the 5 V 1 A adapter capacity (do **not** assume both can run simultaneously).
- [ ] Verify `1N5408` flyback diode polarity across the DC water pump terminals (cathode stripe to `+`, anode to `-`).
- [ ] Reconnect relay `COM` power feed only after electrical checks pass; verify 10-second pump safety lockout triggers and clears only with `RESET_PUMP_LOCKOUT`.

## 4. GSM Module (Pending Physical Integration)
- [ ] Identify exact GSM module model (`SIM800L` 3.7–4.2 V vs `SIM900` 5 V) and dedicated peak-current supply (up to 2 A).
- [ ] Assign verified `SoftwareSerial` pins (e.g., `D7`/`D8`), configure `FARMER_PHONE_NUMBER` locally (never commit to Git), and set `#define ENABLE_GSM_MODEM 1`.
