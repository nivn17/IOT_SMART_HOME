"""Shared base for all emulators: one small PyQt5 window + one MQTT client.

Every emulator:
  * connects to the broker in the background (loop_start) and reconnects by itself,
  * registers a Last Will -> if it crashes, the broker publishes 'offline' for it,
  * publishes 'online' (retained) when connected,
  * passes MQTT events to the GUI thread through Qt signals
    (paho callbacks run in a different thread, and Qt widgets may only be touched
    from the GUI thread).

A subclass builds its widgets, then calls self.start_mqtt(), and may override:
  on_connected()            - called (in the GUI thread) after every (re)connect
  on_message(topic, text)   - called (in the GUI thread) for every received message
"""

import random
import sys

import paho.mqtt.client as mqtt
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

import mqtt_init as cfg


def new_client(client_id):
    """Create a paho client that works with both paho-mqtt 1.x and 2.x."""
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id, clean_session=True)
    except AttributeError:          # paho-mqtt 1.x has no CallbackAPIVersion
        return mqtt.Client(client_id, clean_session=True)


class _Bridge(QObject):
    """Carries events from the MQTT thread to the GUI thread."""
    connected = pyqtSignal(bool)
    message = pyqtSignal(str, str)


class EmulatorWindow(QWidget):

    def __init__(self, device_name, title):
        super().__init__()
        self.device_name = device_name
        self.setWindowTitle(title)
        self.setMinimumWidth(180)

        self.box = QVBoxLayout(self)
        self.conn_label = QLabel('connecting...')
        self.conn_label.setStyleSheet('color: gray')
        self.box.addWidget(self.conn_label)

        self._bridge = _Bridge()
        self._bridge.connected.connect(self._show_connection)
        self._bridge.message.connect(self.on_message)
        self._subscribe_topics = []

    # ---------- MQTT ----------
    def start_mqtt(self, subscribe=()):
        self._subscribe_topics = list(subscribe)
        client_id = f'{self.device_name}-{random.randrange(1, 10_000_000)}'
        self.client = new_client(client_id)
        if cfg.USERNAME:
            self.client.username_pw_set(cfg.USERNAME, cfg.PASSWORD)
        # Last Will: if this device disappears without saying goodbye -> 'offline'
        self.client.will_set(cfg.device_topic(self.device_name), 'offline', qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.connect_async(cfg.BROKER_HOST, cfg.BROKER_PORT, cfg.KEEPALIVE)
        self.client.loop_start()

    def publish(self, topic, payload, retain=False):
        self.client.publish(topic, payload, qos=1, retain=retain)
        print(f'[{self.device_name}] -> {topic}: {payload}')

    def _on_connect(self, client, userdata, flags, rc):        # MQTT thread
        if rc != 0:
            print(f'[{self.device_name}] bad connection, rc={rc}')
            return
        client.publish(cfg.device_topic(self.device_name), 'online', qos=1, retain=True)
        for topic in self._subscribe_topics:
            client.subscribe(topic, qos=1)
        self._bridge.connected.emit(True)

    def _on_disconnect(self, client, userdata, rc):              # MQTT thread
        self._bridge.connected.emit(False)

    def _on_message(self, client, userdata, msg):                # MQTT thread
        text = msg.payload.decode('utf-8', 'ignore')
        print(f'[{self.device_name}] <- {msg.topic}: {text}')
        self._bridge.message.emit(msg.topic, text)

    # ---------- GUI thread ----------
    def _show_connection(self, ok):
        if ok:
            self.conn_label.setText(f'connected: {cfg.BROKER_HOST}')
            self.conn_label.setStyleSheet('color: green')
            self.on_connected()
        else:
            self.conn_label.setText('disconnected - retrying...')
            self.conn_label.setStyleSheet('color: red')

    def on_connected(self):
        pass

    def on_message(self, topic, text):
        pass

    def closeEvent(self, event):
        # A clean disconnect does NOT trigger the Last Will, so say 'offline' ourselves.
        info = self.client.publish(cfg.device_topic(self.device_name), 'offline', qos=1, retain=True)
        info.wait_for_publish(timeout=2)
        self.client.disconnect()
        self.client.loop_stop()
        super().closeEvent(event)


def run(window_class, *args):
    """Start the Qt app with one emulator window."""
    app = QApplication(sys.argv)
    window = window_class(*args)
    window.show()
    sys.exit(app.exec_())
