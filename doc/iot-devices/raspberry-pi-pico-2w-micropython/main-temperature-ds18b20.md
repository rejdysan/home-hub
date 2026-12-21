# Example for 'bedroom' thermometer

Save as `main.py` on the Pico. See [configuration](config.md) for WiFi, MQTT and room settings.

```python
import machine
import network
import time
from umqtt.simple import MQTTClient
import config

import onewire
import ds18x20

ROOM = getattr(config, "room", b"bedroom")
bus = ds18x20.DS18X20(onewire.OneWire(machine.Pin(22)))
probe = None


def sample():
    global probe
    if probe is None:
        roms = bus.scan()
        if not roms:
            raise OSError("DS18B20 unavailable")
        probe = roms[0]
    bus.convert_temp()
    time.sleep_ms(750)
    temperature = bus.read_temp(probe)
    if temperature is None or temperature == 85 or not -50 <= temperature <= 100:
        raise ValueError("Invalid DS18B20 reading")
    return ((b"temperature", temperature),)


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
