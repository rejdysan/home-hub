# Pico connection settings

Save this as `config.py` on each board. Set a unique room and broker account per device. The client ID and MQTT topics use the room. Keep credentials off Git.

```python
wifi_ssid = "wifi_name"
wifi_password = "wifi_password"
mqtt_server = b"192.168.0.X"
mqtt_username = b"pico_bedroom"
mqtt_password = b"replace_me"
room = b"bedroom"  # or b"livingroom" or b"balcony"
# DHCP by default. To retain a fixed address, supply the existing four settings.
# static_ip = ("192.168.0.51", "255.255.255.0", "192.168.0.1", "192.168.0.1")
```
