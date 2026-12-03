# IOT_SMART_HOME — Smart Parking 🅿️

Final project — *Software Development for IoT Systems in a Smart City Environment* (HIT, 65348).

A smart parking lot built on MQTT: emulated devices publish to a broker, a data manager stores
everything in a database and raises warnings/alarms, and a GUI shows the live state of the lot.

## Architecture

```
Emulators (spot sensors, entry button, gate relay) → MQTT broker → Data Manager → SQLite DB
                                                                        ↓
                                                                   Main GUI
```

All topics start with the prefix `hit65348/parking/` (set in `mqtt_init.py`).

| Type | Device | File | Topic | Payload |
|---|---|---|---|---|
| Sensor | Spot Sensor (×5) | `spot_sensor.py` | `spot/1..5` (retained) | `occupied` / `free` |
| Input | Entry Button | `entry_button.py` | `entry/button` | `pressed` |
| Actuator | Gate Relay | `gate_relay.py` | listens `gate/cmd`, reports `gate/status` (retained) | `open` / `close` → `open` / `closed` |
| — | every device | `emulator_base.py` | `devices/<name>` (retained, Last Will) | `online` / `offline` |
| — | Data Manager | *(next)* | `alarm` | Info / Warning / Alarm |

## Files

| File | Role |
|---|---|
| `mqtt_init.py` | broker settings + all topic names, shared by everything |
| `emulator_base.py` | shared base: PyQt5 window + MQTT client, Last Will, auto-reconnect |
| `spot_sensor.py` | emulator #1 — sensor |
| `entry_button.py` | emulator #2 — input |
| `gate_relay.py` | emulator #3 — actuator (auto-closes after 5 s) |
| `start_emulators.bat` | opens all 7 emulator windows |

## How to run

```
pip install -r requirements.txt
start_emulators.bat
```

## Rules

- 2 free spots or fewer → **Warning**
- 0 free spots → **Alarm**, the gate stays closed

## Status

🚧 Work in progress.
