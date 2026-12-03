# IOT_SMART_HOME — Smart Parking 🅿️

Final project — *Software Development for IoT Systems in a Smart City Environment* (HIT, 65348).

A smart parking lot built on MQTT: emulated devices publish to a broker, a data manager stores
everything in a database and raises warnings/alarms, and a GUI shows the live state of the lot.

## Architecture

```
Emulators (spot sensors, entry button, gate relay) ⇄ MQTT broker ⇄ Data Manager → SQLite DB
                                                          ⇅                         ↓
                                                      Main GUI  ←── DB history ─────┘
```

All topics start with the prefix `hit65348/parking/` (set in `mqtt_init.py`).

| Type | Device | File | Topic | Payload |
|---|---|---|---|---|
| Sensor | Spot Sensor (×5) | `spot_sensor.py` | `spot/1..5` (retained) | `occupied` / `free` |
| Input | Entry Button | `entry_button.py` | `entry/button` | `pressed` |
| Actuator | Gate Relay | `gate_relay.py` | listens `gate/cmd`, reports `gate/status` (retained) | `open` / `close` → `open` / `closed` |
| — | every device | `emulator_base.py` | `devices/<name>` (retained, Last Will) | `online` / `offline` |
| — | Data Manager | `manager.py` | listens `#`, sends `gate/cmd` + `alarm` | JSON `{"ts", "level", "text", "free"}` |

## Files

| File | Role |
|---|---|
| `mqtt_init.py` | broker settings + all topic names, shared by everything |
| `emulator_base.py` | shared base: PyQt5 window + MQTT client, Last Will, auto-reconnect |
| `spot_sensor.py` | emulator #1 — sensor |
| `entry_button.py` | emulator #2 — input |
| `gate_relay.py` | emulator #3 — actuator (auto-closes after 5 s) |
| `start_emulators.bat` | opens all 7 emulator windows |
| `manager.py` | Data Manager: collects every message, stores it, decides on the gate, sends alerts |
| `data_acq.py` | SQLite layer — table `messages(id, ts, topic, payload)` in `parking.db` |
| `gui.py` | Main GUI: alert banner + status window, free counter, parking map, chart, devices, DB history, manual gate control |
| `start_all.bat` | starts everything: emulators + manager + GUI |

## How to run

```
pip install -r requirements.txt
start_all.bat
```

Or one by one: `start_emulators.bat`, `python manager.py`, `python gui.py`.

## Demo scenarios

1. **Free spot** — press *Car arrived* → manager sees free spots → sends `open` → gate opens, closes by itself after 5 s.
2. **Lot full** — occupy all 5 spots (Alarm: *Parking is FULL*) → press *Car arrived* → manager refuses, gate stays closed, Alarm: *Entry denied*.
3. **Device failure** — close the gate window → Warning: *gate_relay went offline* (Last Will) → a new car gets an Alarm.

## Rules

- 2 free spots or fewer → **Warning**
- 0 free spots → **Alarm**, the gate stays closed
- a device goes offline → **Warning**; a car arrives while the gate is offline → **Alarm**

## Status

🚧 Work in progress.
