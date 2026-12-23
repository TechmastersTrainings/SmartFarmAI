"""USB serial communication protocol for Arduino UNO (with hardware simulation mode)."""

import time
from dataclasses import dataclass
from typing import Optional

import serial
import serial.tools.list_ports


ARDUINO_RESET_WAIT_SECONDS = 2.2
MAX_COMMAND_LENGTH = 64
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
    firmware_version: str = "SmartFarmUNO:1.1.0-SIM"
    temperature_c: float = 28.5
    humidity_pct: float = 62.0
    soil_raw: int = 620
    ldr_digital: int = 0
    pump_armed: bool = False
    pump_state: str = "OFF"
    buzzer_state: str = "OFF"
    alarm_active: bool = False
    pump_lockout: bool = False
    buzzer_off_at: float = 0.0


class ArduinoSerialClient:
    """Non-blocking USB serial client for SmartFarmUNO firmware with explicit handshake."""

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
        self.firmware_version: Optional[str] = None
        self.async_messages: list[str] = []

    @property
    def is_connected(self) -> bool:
        if self.simulation:
            return True
        return self._ser is not None and self._ser.is_open

    def connect(self) -> bool:
        """Connect to Arduino UNO, wait for auto-reset, and verify device handshake."""
        if self.simulation:
            self.connected_port = "SIMULATION"
            self.firmware_version = self._sim.firmware_version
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

            if self.ping() != "ACK:PONG":
                self.close()
                return False
            ver = self.get_version()
            if not ver.startswith("VERSION:SmartFarmUNO"):
                self.close()
                return False
            self.firmware_version = ver.split(":", 1)[1]
            return True
        except serial.SerialException:
            self.close()
            return False

    def ensure_connected(self) -> bool:
        """Attempt reconnection if serial link was lost."""
        if self.is_connected:
            return True
        return self.connect()

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except serial.SerialException:
                pass
        self._ser = None
        self.connected_port = None
        self.firmware_version = None

    def send_command(
        self,
        command: str,
        expected_prefixes: tuple[str, ...] = ("ACK:", "STATUS:", "SENSORS:", "DIAG_SOIL:", "VERSION:", "ERR:"),
        wait_ack: bool = True,
        ack_timeout: float = 1.5,
    ) -> str:
        """Send a validated newline-terminated command and correlate the response by prefix."""
        cmd = command.strip()
        if not cmd:
            return "ERR:EMPTY_CMD"
        if len(cmd) > MAX_COMMAND_LENGTH:
            return "ERR:CMD_TOO_LONG"
        if "\n" in cmd or "\r" in cmd:
            return "ERR:INVALID_NEWLINE"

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
                    if not line:
                        continue
                    if line.startswith(expected_prefixes):
                        return line
                    # Stash unrelated asynchronous event/telemetry lines instead of treating as ACK
                    self.async_messages.append(line)
                time.sleep(0.02)
            return "ERR:TIMEOUT"
        except serial.SerialException as exc:
            self.close()
            return f"ERR:SERIAL_DISCONNECTED:{exc}"

    def poll_messages(self) -> list[str]:
        """Return buffered async messages plus any complete lines waiting in serial buffer."""
        msgs = list(self.async_messages)
        self.async_messages.clear()
        if self.simulation or not self.is_connected or self._ser is None:
            return msgs
        try:
            while self._ser.in_waiting > 0:
                line = self._ser.readline().decode("utf-8", errors="replace").strip()
                if line:
                    msgs.append(line)
        except serial.SerialException:
            self.close()
        return msgs

    def ping(self) -> str:
        return self.send_command("PING", expected_prefixes=("ACK:PONG", "ERR:"))

    def get_version(self) -> str:
        return self.send_command("VERSION", expected_prefixes=("VERSION:", "ERR:"))

    def request_status(self) -> str:
        return self.send_command("STATUS", expected_prefixes=("STATUS:", "ERR:"))

    def get_sensors(self) -> str:
        return self.send_command("GET_SENSORS", expected_prefixes=("SENSORS:", "ERR:"))

    def arm_pump(self) -> str:
        return self.send_command("ARM_PUMP", expected_prefixes=("ACK:PUMP_ARMED", "ERR:"))

    def disarm_pump(self) -> str:
        return self.send_command("DISARM_PUMP", expected_prefixes=("ACK:PUMP_DISARMED", "ERR:"))

    def stop_pump(self) -> str:
        return self.send_command("STOP_PUMP", expected_prefixes=("ACK:PUMP_STOPPED", "ERR:"))

    def reset_pump_lockout(self) -> str:
        return self.send_command("RESET_PUMP_LOCKOUT", expected_prefixes=("ACK:LOCKOUT_CLEARED", "ERR:"))

    def send_elephant_alert(self, duration_seconds: int = 5) -> str:
        duration = max(1, min(30, int(duration_seconds)))
        return self.send_command(f"ELEPHANT_ALERT:{duration}", expected_prefixes=("ACK:ALERT_ON", "ERR:"))

    def clear_alert(self) -> str:
        return self.send_command("CLEAR_ALERT", expected_prefixes=("ACK:ALERT_CLEARED", "ERR:"))

    def _handle_simulated_command(self, cmd: str) -> str:
        now = time.monotonic()
        if self._sim.alarm_active and now >= self._sim.buzzer_off_at:
            self._sim.alarm_active = False
            self._sim.buzzer_state = "OFF"

        if cmd == "PING":
            return "ACK:PONG"
        if cmd == "VERSION":
            return f"VERSION:{self._sim.firmware_version}"
        if cmd == "STATUS":
            pump = "LOCKOUT" if self._sim.pump_lockout else self._sim.pump_state
            alarm = "ACTIVE" if self._sim.alarm_active else "IDLE"
            return (
                f"STATUS:T={self._sim.temperature_c:.1f},"
                f"H={self._sim.humidity_pct:.1f},"
                f"SOIL={self._sim.soil_raw},"
                f"LDR={self._sim.ldr_digital},"
                f"ARMED={1 if self._sim.pump_armed else 0},"
                f"PUMP={pump},"
                f"BUZZER={self._sim.buzzer_state},"
                f"ALARM={alarm}"
            )
        if cmd == "GET_SENSORS":
            pct = max(0, min(100, int((1020 - self._sim.soil_raw) * 100 / (1020 - 376))))
            return (
                f"SENSORS:T={self._sim.temperature_c:.1f},"
                f"H={self._sim.humidity_pct:.1f},"
                f"SOIL={self._sim.soil_raw},"
                f"SOIL_PCT={pct},"
                f"LDR={self._sim.ldr_digital}"
            )
        if cmd == "ARM_PUMP":
            self._sim.pump_armed = True
            return "ACK:PUMP_ARMED"
        if cmd == "DISARM_PUMP":
            self._sim.pump_armed = False
            self._sim.pump_state = "OFF"
            return "ACK:PUMP_DISARMED"
        if cmd == "STOP_PUMP":
            self._sim.pump_armed = False
            self._sim.pump_state = "OFF"
            return "ACK:PUMP_STOPPED"
        if cmd.startswith("ELEPHANT_ALERT:") or cmd.startswith("ALERT:ELEPHANT:"):
            val = cmd.rsplit(":", 1)[-1]
            if not val.isdigit() or not (1 <= int(val) <= 30):
                return "ERR:BAD_ALERT_DURATION"
            dur = int(val)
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
