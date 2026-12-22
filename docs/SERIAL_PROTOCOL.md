# USB Serial Communication Protocol (`9600` Baud)

All commands and responses are newline-terminated (`\n`) ASCII strings at `9600` baud (`8N1`).

## Boot & Auto-Reset Handling
Opening the USB serial port on Arduino UNO triggers a DTR reset. The Python client (`src/communication/serial_protocol.py`) waits `2.2` seconds after opening the port and flushes the input buffer. Firmware emits `READY:SMARTFARM_UNO` when initialization completes.

## Host → Arduino Commands

| Command | Description | Expected Response |
|---|---|---|
| `PING` | Connectivity check | `ACK:PONG` |
| `STATUS` | Query all sensor and actuator states | `STATUS:T=...,H=...,SOIL=...,LDR=...,PUMP=...,BUZZER=...,ALARM=...` |
| `ALERT:ELEPHANT:<sec>` | Trigger buzzer alarm (`1 <= sec <= 30`) and GSM alert (if enabled) | `ACK:ALERT_ON:<sec>` or `ERR:BAD_ALERT_DURATION` |
| `CLEAR_ALERT` | Immediately silence buzzer alarm | `ACK:ALERT_CLEARED` |
| `RESET_PUMP_LOCKOUT` (or `RESET`) | Clear 10 s irrigation safety lockout after inspection | `ACK:LOCKOUT_CLEARED` |
| `SIM_SMS_1` | Simulate farmer SMS `'1'` sensor report | `ACK:SMS_1:STATUS:...` |
| Any other string | Malformed/unknown command | `ERR:UNKNOWN_CMD:<cmd>` |

## Arduino → Host Async Events
- `EVENT:PUMP_LOCKOUT_TRIGGERED`: Emitted if pump reaches 10 s maximum continuous runtime.
- `EVENT:BUZZER_TIMEOUT_OFF`: Emitted when bounded buzzer alarm expires automatically.
