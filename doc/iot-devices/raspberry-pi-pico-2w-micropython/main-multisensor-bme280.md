# Example for 'balcony' multisensor (temperature, humidity, pressure)

Save as `main.py` on the Pico. See [configuration](config.md) for WiFi, MQTT and room settings.

```python
import machine
import network
import time
from umqtt.simple import MQTTClient
import config

import BME280

ROOM = getattr(config, "room", b"balcony")
i2c = machine.I2C(0, scl=machine.Pin(5), sda=machine.Pin(4), freq=10000)
probe = None


def sample():
    global probe
    if probe is None:
        probe = BME280.BME280(i2c=i2c)
    # The driver sets the compensation value for both other measurements here.
    temperature = probe.read_temperature() / 100
    humidity = probe.read_humidity() / 1024
    pressure = probe.read_pressure() / 25600
    if not (0 <= humidity <= 100 and 800 <= pressure <= 1200):
        raise ValueError("Invalid BME280 reading")
    return ((b"temperature", temperature), (b"humidity", humidity), (b"pressure", pressure))


led = machine.Pin("LED", machine.Pin.OUT)
wdt = machine.WDT(timeout=8000)


def signal_wifi_connecting():
    """Single slow blink during WiFi connection attempts."""
    led.on()
    time.sleep(0.5)
    led.off()
    time.sleep(0.5)

def signal_success():
    """Two quick blinks for successful connection, then stays ON."""
    for _ in range(2):
        led.on()
        time.sleep(0.1)
        led.off()
        time.sleep(0.1)
    led.on()  # LED remains ON to indicate connected state

def signal_error(error_type='general'):
    """Blink patterns to identify different error types."""
    if error_type == 'wifi':
        blinks = 3
        delay = 0.2
    elif error_type == 'mqtt':
        blinks = 4
        delay = 0.15
    elif error_type == 'sensor':
        blinks = 2  # Less critical, fewer blinks
        delay = 0.1
    else:
        blinks = 5  # General/unexpected errors
        delay = 0.15

    for _ in range(blinks):
        led.on()
        time.sleep(delay)
        led.off()
        time.sleep(delay)

def signal_heartbeat():
    """Brief off-pulse to confirm data transmission without serial monitor."""
    led.off()
    time.sleep_ms(50)
    led.on()

def pause(seconds):
    for _ in range(seconds):
        wdt.feed()
        time.sleep(1)


def connect_wifi():
    wlan.active(True)
    if getattr(config, "static_ip", None):
        wlan.ifconfig(config.static_ip)
    wlan.connect(config.wifi_ssid, config.wifi_password)
    for _ in range(20):
        wdt.feed()
        if wlan.isconnected():
            signal_success()
            return
        signal_wifi_connecting()
    wlan.disconnect()
    raise OSError("WiFi unavailable")


def close_client():
    global client
    if client and client.sock:
        try:
            client.sock.close()
        except OSError:
            pass
    client = None


wlan = network.WLAN(network.STA_IF)
client = None
retry = 1
while True:
    wdt.feed()
    try:
        stage = "wifi"
        if not wlan.isconnected():
            close_client()
            connect_wifi()
        stage = "mqtt"
        wdt.feed()
        if client is None:
            client = MQTTClient(b"pico_" + ROOM, config.mqtt_server, port=1883,
                                user=config.mqtt_username, password=config.mqtt_password,
                                keepalive=60)
            client.connect()
        stage = "sensor"
        wdt.feed()
        values = sample()
        stage = "mqtt"
        for prop, value in values:
            wdt.feed()
            client.publish(b"pico/" + prop + b"/" + ROOM, ("%.2f" % value).encode())
        signal_heartbeat()
        retry = 1
        pause(10)
    except Exception as error:
        wdt.feed()
        print(stage, error)
        if stage == "sensor":
            # Re-discover a disconnected probe on the next attempt.
            probe = None
        else:
            close_client()
        signal_error(stage)
        pause(retry)
        retry = min(30, retry * 2)
```
