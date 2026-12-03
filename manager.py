"""Data Manager - the brain of the smart parking.

Runs in a console (no window):  python manager.py      (Ctrl+C to stop)

1. COLLECT  - subscribes to everything under hit65348/parking/#
2. STORE    - writes every message to the SQLite DB (data_acq.py)
3. PROCESS  - keeps the state of the lot: which spots are free, gate, devices
4. DECIDE   - entry button pressed -> open the gate only if a spot is free
5. ALERT    - publishes Info / Warning / Alarm to hit65348/parking/alarm

Alert rules:
  free spots <= WARNING_FREE   -> Warning
  free spots == 0              -> Alarm (and the gate stays closed)
  a device goes offline        -> Warning (detected by its Last Will)

Alert payload (JSON):  {"ts": "...", "level": "Warning", "text": "...", "free": 2}
"""

import json
import random
import threading
import time
from datetime import datetime

import data_acq
import mqtt_init as cfg

WARNING_FREE = 2       # free spots at or below this -> Warning
WARMUP_SEC = 2         # time to collect the retained states before judging the lot
EXPECTED_DEVICES = [f'spot{i}' for i in range(1, cfg.NUM_SPOTS + 1)] + ['entry_button', 'gate_relay']


class Manager:

    def __init__(self):
        self.spots = {}          # spot_id -> 'free' / 'occupied'
        self.devices = {}        # device name -> 'online' / 'offline'
        self.gate = 'unknown'
        self.announced = None    # (level, free) we last announced - avoids repeating ourselves
        self.ready = False
        self.lock = threading.RLock()   # MQTT thread + warm-up timer thread

        self.client = cfg.new_client(f'manager-{random.randrange(1, 10_000_000)}')
        if cfg.USERNAME:
            self.client.username_pw_set(cfg.USERNAME, cfg.PASSWORD)
        self.client.will_set(cfg.device_topic('manager'), 'offline', qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

    # ---------- start / stop ----------
    def start(self):
        self.client.connect_async(cfg.BROKER_HOST, cfg.BROKER_PORT, cfg.KEEPALIVE)
        self.client.loop_start()

    def stop(self):
        info = self.client.publish(cfg.device_topic('manager'), 'offline', qos=1, retain=True)
        info.wait_for_publish(timeout=2)
        self.client.disconnect()
        self.client.loop_stop()

    # ---------- 1. collect ----------
    def on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            print(f'bad connection, rc={rc}')
            return
        print(f'connected to {cfg.BROKER_HOST}')
        client.publish(cfg.device_topic('manager'), 'online', qos=1, retain=True)
        client.subscribe(cfg.ALL_TOPICS, qos=1)
        # Retained states (spots, gate, devices) arrive right after subscribing.
        # Wait a moment so we judge the lot only once we know all of it.
        threading.Timer(WARMUP_SEC, self.finish_warmup).start()

    def on_message(self, client, userdata, msg):
        text = msg.payload.decode('utf-8', 'ignore')
        data_acq.save_message(msg.topic, text)          # 2. store everything
        with self.lock:
            self.process(msg.topic, text)

    # ---------- 3. process ----------
    def process(self, topic, text):
        sub = topic[len(cfg.BASE):]                      # e.g. 'spot/3'

        if sub.startswith('spot/'):
            self.spots[int(sub.split('/')[1])] = text
            if self.ready:
                self.check_lot()

        elif topic == cfg.BUTTON_TOPIC and text == 'pressed':
            if self.ready:
                self.handle_entry()

        elif topic == cfg.GATE_STATUS_TOPIC:
            self.gate = text

        elif sub.startswith('devices/'):
            name = sub.split('/')[1]
            before = self.devices.get(name)
            self.devices[name] = text
            if self.ready and name in EXPECTED_DEVICES and before != text:
                if text == 'offline':
                    self.alert('Warning', f'Device {name} went offline')
                elif before == 'offline':
                    self.alert('Info', f'Device {name} is back online')

    def finish_warmup(self):
        with self.lock:
            self.ready = True
            print(f'state after warm-up: spots={self.spots} gate={self.gate}')
            self.check_lot(force=True)
            offline = [d for d in EXPECTED_DEVICES if self.devices.get(d) != 'online']
            if offline:
                self.alert('Warning', 'Devices not online: ' + ', '.join(offline))

    def free_count(self):
        return sum(1 for state in self.spots.values() if state == 'free')

    # ---------- 4. decide ----------
    def handle_entry(self):
        free = self.free_count()
        if self.devices.get('gate_relay') == 'offline':
            self.alert('Alarm', 'Car is waiting but the gate relay is offline')
        elif free > 0:
            self.client.publish(cfg.GATE_CMD_TOPIC, 'open', qos=1)
            self.alert('Info', f'Car allowed in - gate opened ({free} free)')
        else:
            self.alert('Alarm', 'Entry denied - parking is FULL')

    def check_lot(self, force=False):
        free = self.free_count()
        if free == 0:
            level, text = 'Alarm', 'Parking is FULL - entry blocked'
        elif free <= WARNING_FREE:
            level, text = 'Warning', f'Only {free} free spot(s) left'
        else:
            level, text = 'Info', f'{free} spots free'

        # Announce when the level changes; inside Warning, also when the number changes.
        key = (level, free if level == 'Warning' else None)
        if force or key != self.announced:
            self.announced = key
            self.alert(level, text)

    # ---------- 5. alert ----------
    def alert(self, level, text):
        payload = json.dumps({'ts': datetime.now().strftime('%H:%M:%S'),
                              'level': level, 'text': text, 'free': self.free_count()})
        self.client.publish(cfg.ALARM_TOPIC, payload, qos=1)
        print(f'[{level:7}] {text}')


if __name__ == '__main__':
    data_acq.init_db()
    print(f'DB: {data_acq.DB_FILE}')
    manager = Manager()
    manager.start()
    print('Manager running - Ctrl+C to stop')
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        manager.stop()
        print('stopped')
