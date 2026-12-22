# Hardware Safety & Testing Procedures

> [!CAUTION]
> A previous Arduino UNO was damaged by overheating. Follow all safety checks before energizing any physical load.

## Current Physical Hardware State
- Arduino UNO connected via USB only.
- External 5 V 1 A adapter **OFF**.
- Both relay `COM` power-feed wires **disconnected and isolated**.

## Mandatory Safety Rules
1. **Keep the external adapter OFF during Arduino firmware uploads.**
2. **Never power motors, pumps, or unknown-current loads directly from Arduino GPIO pins.**
3. **Never reconnect relay `COM` wires** until pump, buzzer, and adapter voltage/current ratings and flyback diode (`1N5408`) polarity are verified.
4. **Startup fail-safe**: `SmartFarmUNO.ino` writes `HIGH` (OFF) to `D5` and `D6` before setting `OUTPUT` mode so active-LOW relays do not glitch during USB serial auto-reset.

## Procedure A: Software-Only Verification (Safe, No External Power)
1. Upload `firmware/SmartFarmUNO/SmartFarmUNO.ino` via Arduino IDE with external adapter OFF and relay `COM` wires isolated.
2. Run Python in simulation mode: `python -m src.main --simulate --headless` or `pytest`.
3. Open Serial Monitor at `9600` baud; verify `READY:SMARTFARM_UNO` and test `PING`, `STATUS`, `ALERT:ELEPHANT:3`, `CLEAR_ALERT`, `RESET_PUMP_LOCKOUT`.

## Procedure B: Physical Hardware Verification (Only After Ratings Check)
1. Diagnose YL-69 soil sensor (`~1022` reading) with multimeter/jumper inspection before enabling irrigation.
2. Verify 16×2 I2C LCD at `0x27` displays temperature, humidity, soil reading, and pump status.
3. Verify relay LED indicators toggle cleanly on `D5` and `D6` with `COM` wires still isolated.
4. Only after verifying load ratings and `1N5408` flyback diode orientation, reconnect `COM` power feed and test 10-second pump lockout + `RESET_PUMP_LOCKOUT`.
