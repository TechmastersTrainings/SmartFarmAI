"""USB serial communication protocol for Arduino UNO (with hardware simulation mode)."""

import time
from dataclasses import dataclass
from typing import Optional

import serial
import serial.tools.list_ports


ARDUINO_RESET_WAIT_SECONDS = 2.2
KNOWN_ARDUINO_KEYWORDS = ("arduino", "ch340", "usb serial", "usb-serial", "usbmodem", "ttyacm", "ttyusb")


def find_arduino_port() -> Optional[str]:
    """Attempt to automatically identify an attached Arduino UNO / CH340 serial port."""
    ports = list(serial.tools.list_ports.comports())
    for port in ports:
        desc = f"{port.device} {port.description} {port.manufacturer or ''}".lower()
        if any(kw in desc for kw in KNOWN_ARDUINO_KEYWORDS):
            return port.device
    return None


@dataclass
class SimulatedState:
    temperature_c: float = 28.5
    humidity_pct: float = 62.0
    soil_raw: int = 620
    ldr_digital: int = 0
    pump_state: str = "OFF"
    buzzer_state: str = "OFF"
    alarm_active: bool = False
    pump_lockout: bool = False
    buzzer_off_at: float = 0.0


class ArduinoSerialClient:
    """Non-blocking USB serial client for SmartFarmUNO firmware."""

    def __init__(
        self,
        port: str = "AUTO",
        baudrate: int = 9600,
        timeout: float = 0.2,
        simulation: bool = False,
    ) -> None:
        self.requested_port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.simulation = simulation
        self._ser: Optional[serial.Serial] = None
        self._sim = SimulatedState()
        self.connected_port: Optional[str] = None

    @property
    def is_connected(self) -> bool:
        if self.simulation:
            return True
        return self._ser is not None and self._ser.is_open

    def connect(self) -> bool:
        """Connect to Arduino UNO or initialize simulation mode."""
        if self.simulation:
            self.connected_port = "SIMULATION"
            return True

        target = find_arduino_port() if self.requested_port.upper() == "AUTO" else self.requested_port
        if not target:
            return False

        try:
            self._ser = serial.Serial(
                port=target,
                baudrate=self.baudrate,
                timeout=self.timeout,
                write_timeout=1.0,
            )
            self.connected_port = target
            # Opening serial resets Arduino UNO via DTR; wait for bootloader + setup()
            time.sleep(ARDUINO_RESET_WAIT_SECONDS)
            self._ser.reset_input_buffer()
            return True
        except serial.SerialException:
            self._ser = None
            self.connected_port = None
            return False

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except serial.SerialException:
                pass
            finally:
                self._ser = None
                self.connected_port = None

    def send_command(self, command: str, wait_ack: bool = True, ack_timeout: float = 1.5) -> str:
        """Send a newline-terminated command and optionally read the first response line."""
        cmd = command.strip()
        if not cmd:
            return "ERR:EMPTY_CMD"

        if self.simulation:
            return self._handle_simulated_command(cmd)

        if not self.is_connected or self._ser is None:
            return "ERR:NOT_CONNECTED"

        try:
            self._ser.write((cmd + "\n").encode("ascii", errors="replace"))
            self._ser.flush()
            if not wait_ack:
                return "SENT"
            deadline = time.monotonic() + ack_timeout
            while time.monotonic() < deadline:
                if self._ser.in_waiting > 0:
                    line = self._ser.readline().decode("utf-8", errors="replace").strip()
                    if line:
                        return line
                time.sleep(0.02)
            return "ERR:TIMEOUT"
        except serial.SerialException as exc:
            self.close()
            return f"ERR:SERIAL_DISCONNECTED:{exc}"

    def poll_messages(self) -> list[str]:
        """Non-blocking read of all complete lines currently waiting in the serial buffer."""
        if self.simulation or not self.is_connected or self._ser is None:
            return []
        lines = []
        try:
            while self._ser.in_waiting > 0:
                line = self._ser.readline().decode("utf-8", errors="replace").strip()
                if line:
                    lines.append(line)
        except serial.SerialException:
            self.close()
        return lines

    def send_elephant_alert(self, duration_seconds: int = 5) -> str:
        duration = max(1, min(30, int(duration_seconds)))
        return self.send_command(f"ALERT:ELEPHANT:{duration}")

    def clear_alert(self) -> str:
        return self.send_command("CLEAR_ALERT")

    def request_status(self) -> str:
        return self.send_command("STATUS")

    def reset_pump_lockout(self) -> str:
        return self.send_command("RESET_PUMP_LOCKOUT")

    def ping(self) -> str:
        return self.send_command("PING")

    def _handle_simulated_command(self, cmd: str) -> str:
        now = time.monotonic()
        if self._sim.alarm_active and now >= self._sim.buzzer_off_at:
            self._sim.alarm_active = False
            self._sim.buzzer_state = "OFF"

        if cmd == "PING":
            return "ACK:PONG"
        if cmd == "STATUS":
            pump = "LOCKOUT" if self._sim.pump_lockout else self._sim.pump_state
            alarm = "ACTIVE" if self._sim.alarm_active else "IDLE"
            return (
                f"STATUS:T={self._sim.temperature_c:.1f},"
                f"H={self._sim.humidity_pct:.1f},"
                f"SOIL={self._sim.soil_raw},"
                f"LDR={self._sim.ldr_digital},"
                f"PUMP={pump},"
                f"BUZZER={self._sim.buzzer_state},"
                f"ALARM={alarm}"
            )
        if cmd.startswith("ALERT:ELEPHANT:"):
            parts = cmd.split(":")
            if len(parts) != 3 or not parts[2].isdigit():
                return "ERR:BAD_ALERT_FORMAT"
            dur = max(1, min(30, int(parts[2])))
            self._sim.alarm_active = True
            self._sim.buzzer_state = "ON"
            self._sim.buzzer_off_at = now + dur
            return f"ACK:ALERT_ON:{dur}"
        if cmd == "CLEAR_ALERT":
            self._sim.alarm_active = False
            self._sim.buzzer_state = "OFF"
            return "ACK:ALERT_CLEARED"
        if cmd == "RESET_PUMP_LOCKOUT":
            self._sim.pump_lockout = False
            self._sim.pump_state = "OFF"
            return "ACK:LOCKOUT_CLEARED"
        return f"ERR:UNKNOWN_CMD:{cmd}"
