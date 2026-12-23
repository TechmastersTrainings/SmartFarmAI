# Firmware Compilation Report

## Toolchain & Target
- **Compiler**: `arduino-cli 1.6.1`
- **Core**: `arduino:avr@1.8.8`
- **Target FQBN**: `arduino:avr:uno` (ATmega328P, 32,256 bytes Flash, 2,048 bytes SRAM)
- **Libraries**:
  - `Wire@1.0`
  - `LiquidCrystal_I2C@1.1.2`
  - `DHT sensor library@1.4.7`
  - `Adafruit Unified Sensor@1.2.0`
- **Full Log**: [reports/firmware_compile_log.txt](../reports/firmware_compile_log.txt)

## Compilation Results

| Sketch | Status | Flash Usage | SRAM Usage | Sketch Warnings |
|---|---|---:|---:|---|
| `firmware/SmartFarmUNO/SmartFarmUNO.ino` | **Compiled (0 errors)** | 14,474 B (44%) | 576 B (28%) | 0 in sketch (unused-param warnings in upstream `LiquidCrystal_I2C.cpp` only) |
| `firmware/diagnostics/I2CScanner/I2CScanner.ino` | **Compiled (0 errors)** | 3,834 B (11%) | 404 B (19%) | 0 |
| `firmware/diagnostics/LCDTest/LCDTest.ino` | **Compiled (0 errors)** | 3,308 B (10%) | 257 B (12%) | 0 |

## Upload Status
- **Not uploaded** to physical hardware (supervised physical upload required with external 5 V adapter **OFF** and relay `COM` wires isolated).
