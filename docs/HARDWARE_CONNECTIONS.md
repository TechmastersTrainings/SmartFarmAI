# Hardware Connections & Pin Assignments

## 1. Arduino UNO Pin Mapping (Preserved)

| Component | Signal / Function | Arduino UNO Pin | Notes |
|---|---|---|---|
| DHT11 | Data (Single-Wire) | `D2` | 10 kΩ pull-up resistor recommended |
| Digital LDR Module | Digital Output (`DO`) | `D3` | Ambient light threshold |
| YL-69 Soil Moisture | Analog Output (`A0`) | `A0` | Dry ref: 1020, Wet ref: 376 |
| Pump Relay (5V, Active LOW) | Trigger Input (`IN`) | `D5` | `LOW` = ON, `HIGH` = OFF |
| Buzzer Relay (5V, Active LOW) | Trigger Input (`IN`) | `D6` | `LOW` = ON, `HIGH` = OFF |
| 16×2 I2C LCD | `SDA` | `A4` | I2C address `0x27` (display test pending) |
| 16×2 I2C LCD | `SCL` | `A5` | I2C address `0x27` |

## 2. Unverified Hardware (Do Not Energize Until Verified)

- **GSM Module**: Exact model (`SIM800L` 3.7–4.2 V vs `SIM900` 5 V) and peak current supply (up to 2 A during TX) must be verified before physical connection. Guarded by `#define ENABLE_GSM_MODEM 0` in `SmartFarmUNO.ino`.
- **DC Water Pump & Buzzer**: Exact voltage/current ratings must be verified before reconnecting relay `COM` power feeds. Do not assume both can run simultaneously from the 5 V 1 A adapter.
- **1N5408 Flyback Diode**: Install across inductive DC pump terminals (cathode to `+`, anode to `-`) to suppress back-EMF spikes.
- **YL-69 Soil Sensor**: Pending diagnostic — recently reported `~1022` even in soil (indicates open probe, corroded electrodes, loose `A0` jumper, or YL-38 board fault). Firmware treats `>= 1021` as `SOIL_FAULT` and blocks pump activation.
