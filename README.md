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

| Type | Device | Topic | Payload |
|---|---|---|---|
| Sensor | Spot Sensor (×5) | `parking/spot/1..5` | `occupied` / `free` |
| Input | Entry Button | `parking/entry/button` | `pressed` |
| Actuator | Gate Relay | `parking/gate/cmd` → `parking/gate/status` | `open` / `close` |
| — | Data Manager | `parking/alarm` | Info / Warning / Alarm |

## Rules

- 2 free spots or fewer → **Warning**
- 0 free spots → **Alarm**, the gate stays closed

## Status

🚧 Work in progress.
