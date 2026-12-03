"""Broker settings and topic names - shared by every part of the project.

Change the broker here and every emulator, the manager and the GUI follow.
"""

import paho.mqtt.client as mqtt

# ---------- Broker ----------
BROKER_HOST = 'broker.hivemq.com'   # free public broker (same as in the Hands-On labs)
BROKER_PORT = 1883
USERNAME = ''
PASSWORD = ''
KEEPALIVE = 60                      # seconds

# ---------- Topics ----------
# The public broker is shared by everyone, so all our topics live under one unique prefix.
BASE = 'hit65348/parking/'

NUM_SPOTS = 5

SPOT_TOPICS = BASE + 'spot/+'            # '+' = one level wildcard -> spot/1 ... spot/5
BUTTON_TOPIC = BASE + 'entry/button'     # entry button  -> 'pressed'
GATE_CMD_TOPIC = BASE + 'gate/cmd'       # manager -> gate: 'open' / 'close'
GATE_STATUS_TOPIC = BASE + 'gate/status' # gate -> everyone: 'open' / 'closed'
ALARM_TOPIC = BASE + 'alarm'             # manager -> GUI: Info / Warning / Alarm messages
ALL_TOPICS = BASE + '#'                  # '#' = everything under the prefix


def spot_topic(spot_id):
    """Topic of a single parking spot sensor, e.g. hit65348/parking/spot/3"""
    return f'{BASE}spot/{spot_id}'


def device_topic(device_name):
    """Online/offline status of a device (uses MQTT Last Will)."""
    return f'{BASE}devices/{device_name}'


def new_client(client_id):
    """Create a paho client that works with both paho-mqtt 1.x and 2.x."""
    try:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id, clean_session=True)
    except AttributeError:          # paho-mqtt 1.x has no CallbackAPIVersion
        return mqtt.Client(client_id, clean_session=True)
