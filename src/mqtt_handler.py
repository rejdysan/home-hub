import re
import threading
import time
from typing import Any, Callable, Dict, Optional, Tuple

import paho.mqtt.client as mqtt
from paho.mqtt.client import Client, MQTTMessage

from src.config import config
from src.logger import logger
from src.models import SensorStatus

# Validation constants for MQTT message security
MAX_SENSOR_NAME_LENGTH = 50
MAX_PROPERTY_NAME_LENGTH = 50
VALID_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_\-]+$")  # Alphanumeric, underscore, hyphen only
VALID_PROPERTIES = {"temperature", "humidity", "pressure"}  # Allowed property types
MIN_TEMP_VALUE = -50.0  # Minimum realistic temperature (Celsius)
MAX_TEMP_VALUE = 100.0  # Maximum realistic temperature (Celsius)
MIN_HUMIDITY_VALUE = 0.0
MAX_HUMIDITY_VALUE = 100.0
MIN_PRESSURE_VALUE = 800.0  # hPa
MAX_PRESSURE_VALUE = 1200.0  # hPa

mqtt_connected = False
# Sensor status tracking - stores last seen timestamp per sensor
sensor_last_seen: Dict[str, float] = {}
sensor_monotonic: Dict[str, float] = {}

# Thread safety: Lock to protect shared state accessed by MQTT thread and async tasks
_state_lock = threading.Lock()

# Callback to broadcast sensor updates (set from main.py)
_sensor_callback: Optional[Callable] = None


def set_sensor_callback(callback: Callable):
    """Set callback to notify when sensor data arrives."""
    global _sensor_callback
    _sensor_callback = callback


def get_sensor_status() -> Dict[str, SensorStatus]:
    """Get current online/offline status for all sensors."""
    current_time = time.monotonic()
    status = {}
    with _state_lock:
        for sensor, last_seen in sensor_last_seen.items():
            is_online = (current_time - sensor_monotonic[sensor]) < config.SENSOR_OFFLINE_TIMEOUT
            status[sensor] = SensorStatus(
                online=is_online,
                last_seen=last_seen,
                seconds_ago=round(current_time - sensor_monotonic[sensor], 1),
            )
    return status


def validate_mqtt_message(name: str, prop: str, val: float) -> Tuple[bool, Optional[str]]:
    """
    Validate MQTT message data to prevent injection and ensure data integrity.

    Args:
        name: Sensor name
        prop: Property name (temperature, humidity, pressure)
        val: Sensor value

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Validate sensor name length
    if len(name) > MAX_SENSOR_NAME_LENGTH:
        return False, f"Sensor name too long: {len(name)} > {MAX_SENSOR_NAME_LENGTH}"

    # Validate sensor name format (prevent SQL injection)
    if not VALID_NAME_PATTERN.match(name):
        return False, f"Invalid sensor name format: {name}"

    # Validate property name length
    if len(prop) > MAX_PROPERTY_NAME_LENGTH:
        return False, f"Property name too long: {len(prop)} > {MAX_PROPERTY_NAME_LENGTH}"

    # Validate property name format
    if not VALID_NAME_PATTERN.match(prop):
        return False, f"Invalid property name format: {prop}"

    # Validate property is allowed
    if prop not in VALID_PROPERTIES:
        return False, f"Unknown property type: {prop}. Allowed: {VALID_PROPERTIES}"

    # Validate value ranges based on property type
    if prop == "temperature":
        if not (MIN_TEMP_VALUE <= val <= MAX_TEMP_VALUE):
            return (
                False,
                f"Temperature out of range: {val} (expected {MIN_TEMP_VALUE} to {MAX_TEMP_VALUE})",
            )
    elif prop == "humidity":
        if not (MIN_HUMIDITY_VALUE <= val <= MAX_HUMIDITY_VALUE):
            return (
                False,
                f"Humidity out of range: {val} (expected {MIN_HUMIDITY_VALUE} to {MAX_HUMIDITY_VALUE})",
            )
    elif prop == "pressure":
        if not (MIN_PRESSURE_VALUE <= val <= MAX_PRESSURE_VALUE):
            return (
                False,
                f"Pressure out of range: {val} (expected {MIN_PRESSURE_VALUE} to {MAX_PRESSURE_VALUE})",
            )

    return True, None


def on_connect(
    client: Client,
    userdata: None,
    flags: Dict[str, Any],
    reason_code: int,
    properties: Optional[Any] = None,
) -> None:
    """
    Handle MQTT connection events.

    Args:
        client: MQTT client instance
        userdata: User data (not used in this application)
        flags: Connection flags dictionary
        reason_code: Connection result code (0 = success)
        properties: MQTT v5 properties (optional, not used)
    """
    global mqtt_connected
    if reason_code == 0:
        mqtt_connected = True
        logger.info("✅ MQTT Connected")
        client.subscribe("pico/+/+")
        logger.info("📡 Subscribed to pico/+/+")
    else:
        mqtt_connected = False
        logger.error(f"❌ MQTT Connection Failed: {reason_code}")


def on_disconnect(
    client: Client,
    userdata: None,
    flags: Dict[str, Any],
    reason_code: int,
    properties: Optional[Any] = None,
) -> None:
    """
    Handle MQTT disconnection events.

    Args:
        client: MQTT client instance
        userdata: User data (not used in this application)
        flags: Disconnection flags dictionary
        reason_code: Disconnection result code (0 = clean disconnect)
        properties: MQTT v5 properties (optional, not used)
    """
    global mqtt_connected
    mqtt_connected = False
    if reason_code == 0:
        logger.info("⚠️ Disconnected from MQTT Broker (expected)")
    else:
        logger.warning(f"⚠️ Unexpected disconnect from MQTT Broker: {reason_code}")


def on_message(client: Client, userdata: None, msg: MQTTMessage) -> None:
    """
    Handle incoming MQTT messages.

    Parses topic in format 'pico/{property}/{sensor_name}' and validates/stores the reading.

    Args:
        client: MQTT client instance
        userdata: User data (not used in this application)
        msg: MQTT message containing topic and payload
    """
    parts = msg.topic.split("/")
    if len(parts) != 3 or parts[0] != "pico" or len(msg.payload) > 64:
        return
    prop, name = parts[1:]
    try:
        text = msg.payload.decode().strip()
        # Support the old Pico example as well as numeric firmware.
        suffix = {"temperature": "C", "humidity": "%", "pressure": "hPa"}.get(prop, "")
        value = float(text.removesuffix(suffix))
    except ValueError:
        logger.warning("Invalid sensor value")
        return
    valid, reason = validate_mqtt_message(name, prop, value)
    if not valid:
        logger.warning("Rejected MQTT reading: %s", reason)
        return
    name = name.lower()
    with _state_lock:
        sensor_last_seen[name] = time.time()
        sensor_monotonic[name] = time.monotonic()
    callback = _sensor_callback
    if callback:
        callback(name, prop, value)


def setup_mqtt() -> mqtt.Client:
    """Initialize and configure MQTT client."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    # Set credentials if provided
    if config.MQTT_USER and config.MQTT_PASS:
        client.username_pw_set(config.MQTT_USER, config.MQTT_PASS)
        logger.info("MQTT authentication configured")

    # Assign callbacks
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    # Configure reconnection logic
    client.reconnect_delay_set(min_delay=1, max_delay=120)

    return client
