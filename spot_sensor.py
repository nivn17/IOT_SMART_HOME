"""Emulator #1 - SENSOR: parking spot sensor (one window per spot).

Usage:  python spot_sensor.py <spot_id>      e.g.  python spot_sensor.py 3

Click the button to park / leave. Every change is published (retained) to
hit65348/parking/spot/<id> as 'occupied' or 'free'.
Retained = a manager that starts later still gets the current state of every spot.
"""

import sys

from PyQt5.QtWidgets import QPushButton

import mqtt_init as cfg
from emulator_base import EmulatorWindow, run


class SpotSensor(EmulatorWindow):

    def __init__(self, spot_id):
        super().__init__(f'spot{spot_id}', f'Spot {spot_id}')
        self.spot_id = spot_id
        self.occupied = False

        self.btn = QPushButton()
        self.btn.setMinimumHeight(70)
        self.btn.clicked.connect(self.toggle)
        self.box.addWidget(self.btn)
        self._paint()

        self.move(20 + (spot_id - 1) * 200, 40)     # 5 windows side by side
        self.start_mqtt()

    def on_connected(self):
        self.send_state()           # tell the broker our state after every (re)connect

    def toggle(self):
        self.occupied = not self.occupied
        self._paint()
        self.send_state()

    def send_state(self):
        state = 'occupied' if self.occupied else 'free'
        self.publish(cfg.spot_topic(self.spot_id), state, retain=True)

    def _paint(self):
        if self.occupied:
            self.btn.setText(f'Spot {self.spot_id}\nOCCUPIED')
            self.btn.setStyleSheet('background-color: #e74c3c; color: white; font-size: 16px')
        else:
            self.btn.setText(f'Spot {self.spot_id}\nFREE')
            self.btn.setStyleSheet('background-color: #2ecc71; color: white; font-size: 16px')


if __name__ == '__main__':
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit('usage: python spot_sensor.py <spot_id>')
    run(SpotSensor, int(sys.argv[1]))
